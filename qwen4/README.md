# q4

An inference engine for **Qwen4-35B-A3B** in C11. It runs on GGML, with Metal
on Apple silicon, and reads the GGUF files directly. Single user, single
sequence: completion, chat, an agent, perplexity and benchmarks.

## Status

- **Exact.** The logits are bit-identical to llama.cpp's at the commit in
  `third_party/ggml/VENDORED.txt` when GGML's Metal fusions are off on both
  sides. This holds for short prompts one token at a time, for a 322-token
  batch, for the sparse QSA path over 2300 tokens (`--force-qsa`) and for
  prompts with images. The tokenizer is identical. Perplexity on 8160 tokens:
  4.2820 against llama.cpp's 4.2941 (±0.11).
- **Images.** The model's vision projector (`mmproj-F16.gguf`) runs in C on
  GGML. Token layout, image embeddings and logits match llama.cpp's libmtmd
  bit for bit, and encoding is as fast (`docs/VISION.md`).
  Details in `docs/OPTIMIZATIONS.md`, section 4.
- **Speed.** Apple M2 Max, UD-Q4_K_M, `q4 --bench` alternated with
  `llama-bench -fa 1` (8 ABBA blocks, one session, 2026-12-05, the build with
  the vendored GGML patches 0001–0009):

  | | prefill 512 | decode (tg128) |
  |---|---|---|
  | q4 | 823–934 tok/s | 64.0–66.5 tok/s |
  | llama.cpp | 815–911 tok/s | 47.9–50.3 tok/s |
  | q4 / llama.cpp | +0.4% to +2.8% in seven blocks, median +1.8% | **+34.6% ± 0.7%**, per block +31.2% to +36.8% |

  Another program was compiling at times: a run started only on a quiet
  machine, and three blocks were still hit (without them: +35.3% ± 0.5%). Both
  engines read about 5% less than in the morning of the same day (q4 68.8 to
  70 tok/s, llama.cpp 50.0 to 51.8), so the ratio is the result, not the
  tok/s. `q4 --bench` decodes after its 512-token prompt, `llama-bench -n 128`
  from an empty context; the next table is at the same depth.

  Decode at matched context depth (tg128 after D tokens; `llama-bench -d D`;
  3 ABBA blocks per depth, *preliminary*):

  | depth D | 512 | 2048 | 4096 | 8192 | 16384 |
  |---|---|---|---|---|---|
  | q4 decode, tok/s | 65.2 | 58.6 | 58.5 | 57.4 | 54.2 |
  | llama.cpp decode, tok/s | 48.8 | 47.5 | 47.5 | 46.3 | 45.9 |
  | q4 / llama.cpp | +33.7% ± 0.2% | +23.4% ± 0.1% | +23.3% ± 0.3% | +24% ± 3% | +18.0% ± 0.4% |
  | q4 prefill D, tok/s | 916 | 859 | 815 | 780 | 759 |
  | llama.cpp prefill D, tok/s | 904 | 843 | 801 | 786 | 776 |
  | q4 / llama.cpp | +1.3% ± 0.2% | +1.9% ± 0.2% | +1.7% ± 0.8% | -0.8% ± 1.0% | -2.2% ± 1.7% |

  Up to 2051 tokens q4 attends densely, which is exact there and faster;
  past that both engines run the QSA indexer and the decode lead is the
  kernels' alone. The 8192 column had a compiler running in every block.

  The decode lead comes from Metal kernel changes in the vendored GGML
  (`third_party/ggml/VENDORED.txt`), each with bit-identical logits and a
  switch, measured one at a time: +7.4% ± 0.4% for the short-row mat-vecs
  (patch 0001), +0.75% ± 0.30% for the silu fused into the hyper-connection
  mat-vec (0002), +19.7% ± 0.5% for the delta-net, hyper-connection and
  convolution steps and the MoE tail of one token as single kernels, an exact
  test for kernels that may run together and the logits' top-k on every GPU
  core (0003–0008; 57.5 → 68.8 tok/s, 10 ABBA blocks), +1.0% ± 0.3% for a
  decode step handed to the GPU after 32 encoded nodes instead of 256 (0009),
  +4.1% ± 0.1% past 2051 tokens for the cells of sparse attention selected by
  one kernel instead of four dispatches (0010; prefill +6.9% ± 0.7% there),
  +0.3% ± 0.2% for the largest logit found in two dispatches when one
  candidate is asked for (0011), +0.8% ± 0.1% past 2051 tokens for a sparse
  attention kernel with less bookkeeping per cell (0013);
  and from the graph: the `1/hc` fold (+0.69% ± 0.47%), the order of the
  attention layers' nodes (+1.2% ± 0.2%), the next token's first layer run
  while the host samples (+1.4% ± 0.2% to +2.3% ± 0.3%), and past 2051 tokens
  the indexer's pooled keys computed only when a token completes a pool
  (+0.5% ± 0.2%). The batch attention hint that makes
  prefill bit-identical costs q4 3% of prefill. A decode step reads 3.24 GB
  of weights; where the time goes is in `docs/OPTIMIZATIONS.md`, section 1.

  oMLX 0.8.5 (MLX) with the oQ4e checkpoint is still ahead in decode (same
  session, its own benchmark; 8 ABBA blocks at 1024 tokens of context, 2 at
  the others, *preliminary*):

  | context | 1024 | 4096 | 16384 |
  |---|---|---|---|
  | q4 decode, tok/s | 65.5 | 58.2 | 54 |
  | oMLX decode, tok/s | 72.9 | 70.0 | 68.5 |
  | oMLX with its lossless MTP, tok/s | 83.9 | 67–76 | 74–92 |
  | q4 prefill, tok/s | 909 | 815 | 715–787 |
  | oMLX prefill, tok/s | 806 | 822 | 770–794 |

  At 1024 tokens oMLX decodes 11.2% ± 0.4% faster without speculation (14% in
  the morning, 36% before patches 0003–0008) and 28% ± 2% faster with MTP; q4
  prefills 12.8% ± 0.2% faster. Deeper, oMLX's decode lead grows to 20% and
  about 26%, because q4 loses a tenth of its decode speed where the QSA
  indexer starts and oMLX does not; prefill is within 1% at 4096. The 16384
  runs were disturbed by a compiler. Perplexity is the same (4.2798 against
  4.2820). Details are in `docs/OPTIMIZATIONS.md`, sections 6 and 7.

  With patch 0010 and the optional requantized copy of the model (below),
  measured again on 2026-12-06 (8 blocks per context length, oMLX's own
  benchmark in the same session):

  | context | 1024 | 4096 |
  |---|---|---|
  | q4 decode, original file, tok/s | 65.3 | 60.2 |
  | q4 decode, requantized copy, tok/s | 69.8 | 64.3 |
  | oMLX decode, tok/s | 72.7 | 70.5 |
  | oMLX with its lossless MTP, tok/s | 81.3 | 73.5 |
  | q4 prefill, original / copy, tok/s | 904 / 871 | 815 / 785 |
  | oMLX prefill, tok/s | 813 | 824 |

  The copy reads fewer bytes per token than oMLX's checkpoint (2.81 against
  2.92 GB) and brings q4's decode from 10.2% ± 0.3% behind oMLX to
  3.9% ± 0.4% behind at 1024 tokens, and to 8.9% ± 0.2% behind at 4096
  (`docs/OPTIMIZATIONS.md`, section 9, with everything that was tried and
  dropped).

  With the first layer run ahead of time, the lazy pools and patches 0011 to
  0013 as well (the same day, 8 blocks per context length, the requantized
  copy, oMLX without MTP):

  | context | 1024 | 4096 |
  |---|---|---|
  | q4 decode, tok/s | 71.75 | 66.56 |
  | oMLX decode, tok/s | 72.25 | 69.49 |
  | q4 against oMLX, decode | −0.7% ± 0.1% | −4.2% ± 0.2% |
  | q4 against oMLX, prefill | +7.9% ± 0.4% | −5.2% ± 0.4% |
  | oMLX with its lossless MTP, tok/s (median) | 82.3 | 72.9 |

  q4 does not pass oMLX in decode. At 1024 tokens it is 0.10 ms of a 13.9 ms
  step behind; past 2051 tokens the difference is the sparse attention step.
  What is left there needs another order of sums in the attention kernel,
  which changes the last bit of the logits, so it is not in
  (`docs/OPTIMIZATIONS.md`, sections 10 and 11). MTP speculative decoding,
  which puts oMLX further ahead, is in q4 since 2026-12-09 as the option
  `--mtp` (below, and section 13).

- **Speculative decoding, `--mtp`** (off by default). The model's MTP block
  drafts the token after the next, and the two are evaluated as one batch of
  two; when the model then chooses the draft, its pass has already run. The
  text is the model's own at any temperature: the caller samples from the
  logits of the true prefix, and in 20 pairs of runs the text was the same
  with and without it. The logits come from other kernels (a batch of two
  is summed in another order): over 3200 decode steps the top token never
  changed, and the KL of a step was 4.3e-5 on average in the worst of 12
  runs (7.1e-3 the largest single step). What it gains
  is the text's (8 ABBA blocks each, `q4 --bench --mtp -f PROMPT`):

  | file | text | without | `--mtp` | gain |
  |---|---|---|---|---|
  | UD-Q4_K_M | essay | 73.0 tok/s | 78.3 | +7.2% ± 0.5% |
  | | code | 74.0 | 87.7 | +18.5% ± 0.2% |
  | | a novel, after 3000 tokens of it | 67.3 | 64.1 | −4.7% ± 0.5% |
  | antirez's Q4_K routed BF16 | essay | 49.8 | 64.2 | +29.0% ± 0.8% |
  | | code | 51.4 | 70.7 | +37.3% ± 0.4% |
  | | a novel, after 3000 tokens of it | 47.8 | 47.7 | −0.2% ± 0.5% |

  It pays by how often the draft is right (79 to 86% on the essay, 93 to 95%
  on code, 60% of the few evaluated on the novel) and by how little a second
  token costs in a batch: a third of a step on the BF16 file, half a step
  on the K-quant one, where the fused kernels of a decode step are written
  for one token.

  On antirez's file and the same two prompts, ds4 with its own `--mtp`
  writes 52 and 55 tok/s, q4 60 and 64 (each engine's command, two runs
  each; without speculation 37 and 37 against 47 and 46).

  A draft the block is unsure of is not evaluated, and on a text where
  drafting does not pay the session stops drafting for a while by itself.
  It decides that on its own timings, so two runs of one command may draft
  different steps; `Q4_MTP_PAUSE=0` turns the pause off, and a run then
  repeats bit for bit. The first layer ahead of time is off with `--mtp`.

- **Speculative decoding, `--copy`** (off by default, not with `--mtp`).
  Where the context last said what the text now ends with, the tokens that
  followed there are the draft: up to seven go with the next token as one
  batch, and the model keeps those it would have written itself. How many
  go is decided at every step by how often such drafts were right and what
  a batch of that size costs (`docs/OPTIMIZATIONS.md`, section 14), so on
  text with nothing to copy it drafts almost never. The text and the
  tolerance are as with `--mtp`: in 200 steps of a code rewrite and of an
  essay, greedy, and of the essay sampled, the text was the same and the
  top token never changed (a KL of 5.8e-3 the largest single step). The first layer ahead of time stays on. What it
  gains is the text's (8 ABBA blocks each, `q4 --bench --copy -f PROMPT`,
  on a loaded machine):

  | text | without | `--copy` | gain |
  |---|---|---|---|
  | two C functions rewritten with a name changed | 57.8 tok/s | 117.2 | +103.4% ± 4.1% |
  | a README section quoted and explained | 55.7 | 61.3 | +10.3% ± 2.1% |
  | an essay from one line | 51.5 | 52.6 | +2.4% ± 1.2% |

- **The n-gram table** (11.5 GB) stays in its file and is read where it lies.
  After load, background threads read it once into the page cache (2.1 s on
  the M2 Max) when it fits in memory beside the model; until then 16 threads
  gather the rows of a batch in parallel. From a cold cache this cut the row
  gather of a 2048-token prefill from 2.2 s to 0.23 s. Details in
  `docs/OPTIMIZATIONS.md`, section 2.

## Build

```sh
make            # builds or updates the vendored GGML (CMake), then q4
make test       # unit tests, no model needed
make tools      # compare_logits, dispatch_bench, weight_budget, requant
make oracle     # build/llama_logits and build/llama_mtmd, linked to ref/llama.cpp (validation only)
```

It needs a C11 compiler, CMake and Ninja, and macOS for Metal. On other
platforms it runs on GGML's CPU backend.

## Use

```sh
M=Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf    # the other shards are found next to it

./build/q4 -m $M -p "The capital of Italy is" -n 32      # greedy completion
./build/q4 -m $M --chat                                   # chat (thinking on)
./build/q4 -m $M --chat --effort off                      # chat without thinking
./build/q4 -m $M --chat -p "What is this?" --image a.jpg  # a question about an image
./build/q4 -m $M --agent --cwd ~/src/project              # the agent, in a directory
./build/q4 -m $M --bench                                  # pp512 / tg128
./build/q4 -m $M --chat --mtp                             # speculative decoding (faster on predictable text)
./build/q4 -m $M --bench --mtp -f prompt.txt              # what --mtp gains on a text, in ABBA blocks
./build/q4 -m $M --agent --copy --cwd ~/src/project       # drafts copied from the context (faster where the text repeats it)
./build/q4 -m $M --bench --copy -f prompt.txt             # what --copy gains on a text, in ABBA blocks
./build/q4 -m $M --ppl text.txt --ppl-chunks 32           # perplexity, llama-perplexity's convention
./build/q4 -m $M --ppl text.txt --ppl-dump nll.txt         # the same, and a line per scored token (for tools/ppl_diff.py)
tools/compare.sh $M [text.txt]                            # validation against llama.cpp
```

`-m` takes the first shard of a split GGUF or a GGUF in one file. The n-gram
table may be a shard of its own (unsloth's files) or lie in the same file as
the weights, as in ds4's `Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf` (antirez: the
routed experts at Q4_K, everything else and the table in BF16, 65 GB). Either
way the table is read from the file and never handed to the GPU.

Chat uses linenoise for line editing and history (`~/.q4_history`). `/reset`
clears the conversation. `/effort` shows the reasoning levels the model's
template has (`off`, `low`, `high`, `xhigh`): the arrow keys move, Enter
takes one, Esc leaves it as it was; `/effort low` sets it directly. The
template states the level once, at the start of the conversation, so a
conversation under way is read again under the new one (the agent has the
same command). The `<think>` tags are not printed: the answer
starts on a new line after the reasoning. On a terminal the reasoning is gray
and the answer white (`NO_COLOR=1`, or output to a file or pipe, turns the
colors off). On a terminal the last row is a status bar with the prefill
and decode speed of the last reply and the context used out of the maximum;
without a terminal the same figures follow each reply. A reply runs until the
model ends it or the context is full (`-n N` sets a limit). To attach an
image, drop its file on the terminal or paste or type its path anywhere in
the line. A pasted path is shown folded as `[Image #1]`, and Ctrl-V attaches
a picture copied to the clipboard. The image is read when you press Enter. The projector is the `mmproj*.gguf` next
to the model or in its parent directory, or `--mmproj FILE` (`docs/VISION.md`). `--prompt-cache FILE` restores the state of an
identical prompt instead of recomputing it. `--ple-warm auto|on|off` controls
the background read of the n-gram table into the page cache, `--ple-readers N`
the threads that gather its rows (1 = serial). While the host samples, the
GPU already runs the first layer for the most likely next token, which takes
2 GB for a copy of the token embeddings; `--no-ahead` turns that off (same
results, decode about 2% slower). `./build/q4 -h` lists every option.

`--agent` makes the model a general-purpose agent in one directory (`--cwd
DIR`, by default the current one). It works in a loop (understand, design,
execute, observe, evaluate, correct) and reports only what a tool result
showed. It reads, writes and edits files there, runs programs through the
shell after asking you (`--yes` stops the questions), keeps the requirements
and their checks with `todo`, searches the web and reads pages in a Chrome of
its own that it drives over the DevTools Protocol (`--no-web` turns that off,
`--chrome-attach` uses your running Chrome), and looks at images. The
directory's `AGENTS.md` is part of its instructions.

What it knows about kinds of work lives in **skills**, Markdown guides it
loads when a task needs one: `skills/` here (software, formal reasoning,
design, graphics, Blender, Blockbench, testing), `~/.q4/skills/` and the
project's `.q4/skills/`. A skill's front matter names the programs it uses,
and the agent's instructions say which of them are installed. A new kind of work is a new
guide, not a change to q4.

Three rules are mandatory. Formal work (a proof, a non-trivial exact
computation, a correctness or complexity claim, an optimum, a
counterexample) goes to Quaerens, the prover and solver of the parent
project built beside q4 (`make quaerens`), and the answer comes from its
verdicts; nothing else goes there. Anything with an interface goes through
the design pipeline of DStudio (`design_system`, `craft`, `design_check`,
`see_page`, `critique`, `deliver`). Anything else with a visual form (an
image, a texture, a 3D model, a chart) is made with the tool you name, or by
code kept in the project, then rendered, looked at with `view_image` and
judged with `critique`. q4 reminds the model in the tool results when one of
these is due.

Started without a task on a terminal, it clears the screen and shows one
row: the model, its weights and the memory the process holds (`/help` shows
the directory, the effort, the context and the approvals).
You can keep typing while it works: the message is queued and read after the
tool call in progress. Conversations are saved as they go: `/resume` (or
`--resume` at startup) continues one of the directory's. With `-p` it does one task and exits. `docs/AGENT.md`
describes the tools, the skills, the approvals, the browser and how the context is
managed.

### A smaller copy of the model (optional)

A decode step is bound by the bytes it reads, and the largest tensors of the
UD-Q4_K_M file are Q8_0. `tools/requant` writes a copy with chosen tensors
at another type; this is the one change here that alters the model's
arithmetic, so it is never done for you and the original stays the default:

```sh
make tools
build/requant $M copy/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf q6_K \
    ^output.weight attn_qkv_gate ssm_out attn_q.weight attn_output.weight
./build/q4 -m copy/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf --chat
```

Half a minute, 23 GB (the n-gram shard is cloned, not copied). The step
reads 2.81 GB instead of 3.24 and decodes 6 to 7% faster; prefill is 4%
slower. The cost, measured token by token against the original on 24480
tokens (`q4 --ppl TEXT --ppl-dump FILE` on each file, then
`tools/ppl_diff.py`): perplexity +0.16% ± 0.22%, which is what the model's
own rounding moves it by (+0.13% ± 0.15% between fused and unfused Metal
kernels on the original file). The engine is as exact on the copy as on the
original: `tools/compare.sh` passes on it against llama.cpp. Fewer bits were
tried and cost more than they gave (`docs/OPTIMIZATIONS.md`, section 9).

Environment variables for diagnosis:

| Variable | Effect |
|---|---|
| `Q4_PROFILE=1` | host time per phase, graph size, op histogram |
| `Q4_TRACE=1` | prints statistics and a bit hash of named tensors |
| `Q4_TRACE_NAMES` | sets which tensors are traced, as comma-separated name prefixes |
| `Q4_TRACE_DIR` | also dumps the traced tensors to this directory |
| `Q4_TRACE_VIT=1` | traces the vision encoder's tensors (names as in libmtmd) |
| `Q4_AHEAD=0` | as `--no-ahead`: the GPU does not run the next token's first layer while the host samples (same results, slower decode, 2 GB less memory) |
| `Q4_MTP_PMIN=P` | with `--mtp`, the least probability the MTP block must give a draft for it to be evaluated (default 0.3; 0: every draft, 2: none) |
| `Q4_MTP_PAUSE=0` | with `--mtp`, never stop drafting on a text where it does not pay (the pause follows the session's timings; without it a run repeats bit for bit) |
| `Q4_COPY_K=K` | with `--copy`, carry every draft found, K tokens of it at most, whatever the rule says (for measuring passes; with `Q4_PROFILE=1` the passes are timed by rows, and the drafts found are counted by how many of their first tokens were right) |
| `Q4_POOL_LAZY=0` | past 2051 tokens, pools the QSA indexer's keys at every decode step instead of only when a token completes a pool of four (same results, slower decode) |
| `GGML_METAL_FUSION_DISABLE=1` | turns off GGML's Metal fusions, for bit-exact comparisons |
| `GGML_METAL_MV_TUNE=0` | uses the stock GGML mat-vec shapes instead of patch 0001's and, for the Q6_K rows of 512 values that only the requantized copy has, patch 0012's (same results, slower decode) |
| `GGML_METAL_SILU_MV=0` | applies the hyper-connection silu as its own kernel instead of inside the next mat-vec (patch 0002; same results, slower decode) |
| `GGML_METAL_GDN_STEP=0` | runs the delta-net step of one token (q/k norms through the gated output norm) as 10 kernels instead of one (patch 0003; same results, slower decode) |
| `GGML_METAL_HC_STEP=0` | runs the hyper-connection step of one token as 7 kernels instead of 3 (patch 0004; same results, slower decode). `1` keeps only the combine + norm kernel, `2` only the up mat-vec + gated sum |
| `GGML_METAL_RANGE_EXACT=0` | restores GGML's stock test for nodes that may run without a barrier between them, which also separates nodes whose tensors are only neighbours in memory (patch 0005; same results, slower decode) |
| `GGML_METAL_MOE_TAIL=0` | runs the end of a MoE block of one token (weighted sum of the experts, shared expert, combine, norm) as 4 kernels instead of one (patch 0006; same results, slower decode) |
| `GGML_METAL_CONV_STEP=0` | runs the causal convolution of one token (cache + new column, cache update, convolution + silu) as 3 kernels instead of one (patch 0007; same results, slower decode) |
| `GGML_METAL_TOPK_MT=0` | selects the top-k logits with GGML's stock kernel, on one GPU core, instead of patch 0008's 32 threadgroups (same results, slower decode) |
| `GGML_METAL_CB_RAMP=0` | hands a graph to the GPU as stock GGML does, after its first 256 nodes are encoded, instead of after 32 (patch 0009; same results, the GPU waits 0.19 ms longer before each decode step) |
| `GGML_METAL_QSA_SELECT=0` | past 2051 tokens, selects the cells of sparse attention with GGML's four stock dispatches per layer (top-k, mask fill, mask scatter, mask scan) instead of patch 0010's single kernel (same results, slower decode and prefill) |
| `GGML_METAL_TOPK_ONE=0` | finds the single candidate of greedy decoding with patch 0008's radix select (six dispatches) instead of patch 0011's two maximum passes (same results, slower greedy decode) |
| `GGML_METAL_FA_LEAN=0` | past 2051 tokens, runs the sparse attention of a decode step with GGML's stock kernel instead of patch 0013's lean form (same results, slower decode) |

## Layout and rules

See `AGENTS.md`: no C++ in our code, GGML only through its C headers,
exactness before speed, and measurements before claims.
