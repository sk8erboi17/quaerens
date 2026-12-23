# Optimizations and measurements

Every idea tried on q4, adopted or rejected, with its numbers. Unless a section
specifies otherwise, measurements use an Apple M2 Max (38-core GPU, 96 GB
unified memory) and the model
`unsloth/Qwen4-35B-A3B-GGUF` UD-Q4_K_M (2 shards, 35.17 GB), GGML and
llama.cpp at the commit in `third_party/ggml/VENDORED.txt`.

Speed numbers are from `q4 --bench` and `llama-bench` in alternating order.
The GPU heats up over a session: the same q4 build measured 935 and then
730 tok/s prefill twenty minutes apart. Only adjacent pairs are compared, and
the number of pairs is given with each result. AGENTS.md asks for at least 8
ABBA blocks. Results with fewer are marked *preliminary*.

## 1. Where a decode step goes

Measured with `tools/dispatch_bench.c`, `tools/weight_budget.c` and
`Q4_PROFILE=1` (Metalworking ch. 3: measure the roof, do not assume it).

| Quantity | Value | How |
|---|---|---|
| Streaming read roof (F16 mat-vec) | 350–365 GB/s | `dispatch_bench`, 0.5–2.1 GB per call |
| Dependent dispatch (tiny op, chain) | 1.95–2.2 µs | 2000 chained `ggml_scale` |
| Independent dispatch | 0.9 µs | 2000 unchained ops |
| Weight bytes read per token | 3.24 GB | `weight_budget`: experts at 8/256; token and PLE tables are gathered rows |
| Bandwidth floor per token | ~9.1 ms | 3.24 GB / 355 GB/s |
| Decode graph | 4524 nodes, 2832 compute ops, ~1790 dispatches | after the Metal fusions (`GGML_METAL_FUSION_DEBUG=1`) |
| Dispatch-latency floor | ~3.5 ms | ~1790 × ~2 µs |
| Host time per decode token | 0.10 ms | graph reuse, input upload, readback |
| Measured decode step | 20.4 ms (49 tok/s) | short context, before GGML patch 0001 |
| Measured decode step, later session | 19.1 ms (52.2 tok/s) stock kernels; 17.8 ms (56.1 tok/s) with patch 0001 | `--bench-tg 128`, 8 ABBA blocks |

Ceiling with the stock kernels running at the bandwidth roof: about
9.1 + 3.5 ≈ 12.6 ms, about 79 tok/s. The rest of the gap (about 8 ms) is
kernels running below the roof.

Bytes per token, largest first:

| Tensor | MB | Type |
|---|---|---|
| `attn_qkv_gate` (30 DeltaNet layers) | 802 | Q8_0 |
| `output` (head) | 540 | Q8_0 |
| `ssm_out` | 267 | Q8_0 |
| `ffn_down_exps` (8 of 256) | 245 | Q5_K, Q6_K |
| `ffn_gate_exps`, `ffn_up_exps` | 201 + 201 | IQ4_XS, Q4_K, Q5_K |
| `attn_q` | 190 | Q8_0, Q5_K |
| 4 hyper-connection matrices per layer | 365 | Q8_0, Q5_K |
| `ffn_gate_inp` (router) | 86 | F32 |
| shared expert | 136 | Q8_0, Q5_K |

Latency and bandwidth of the GGML Metal mat-vec kernels on the model's shapes
(`dispatch_bench mv`: synthetic weights; expert cases read 8 distinct experts;
300 ms of warm-up so the GPU reaches its sustained clock; best of 20).
*Chained* runs each mat-vec on the previous one's output, the way a decode
step meets it. *Concurrent* runs them independently. Stock kernels, then the
tuned ones of section 2:

| Kernel | K → M | Type | chained µs, stock | concurrent GB/s, stock | chained µs, tuned |
|---|---|---|---|---|---|
| `attn_qkv_gate` | 2048 → 12288 | Q8_0 | 75.4 | 375 | = |
| `ssm_out` | 4096 → 2048 | Q8_0 | 31.3 | 358 | = |
| output head | 2048 → 248320 | Q8_0 | 1425 | 364 | = |
| hc down/inject | 8192 → 260 | Q8_0 | 11.4–11.9 | 314 | = |
| **hc up** | **256 → 8192** | **Q8_0** | **20.5** | **122** | **11.1** |
| hc up | 256 → 8192 | Q5_K | 22.6 | 72 | 12.3 |
| router | 2048 → 256 | F32 | 10.1–10.4 | 305 | = |
| shared expert up/gate | 2048 → 512 | Q8_0 | 8.2–8.9 | 271 | = |
| shared expert down | 512 → 2048 | Q8_0 | 9.1 | 170 | = |
| up/gate experts (×8) | 2048 → 512 | IQ4_XS / Q4_K / Q5_K | 25.1 / 21.0 / 28.7 | 263 / 321 / 266 | = |
| down experts (×8) | 512 → 2048 | Q6_K | 32.3 | 248 | = |
| **down experts (×8)** | **512 → 2048** | **Q5_K** | **54.3** | **112** | **29.9** |

The chained numbers include ~2 µs of dispatch. Where M < K the chain pads the
output back to K with an op of its own, whose time is subtracted (the first
version of this table did not: `ssm_out` 38.0, hc down/inject 16.7, router
16.2, shared expert up/gate 13.9). The shapes under 3 MB are still read less
reliably here than in place (section 6, `tools/cb_times.py`): a chain of 40
to 80 of them is over in under a millisecond, and some runs catch the GPU at
a low clock (shared expert down: 8.6 or 21 µs).

Large-K mat-vecs run at the bandwidth roof when concurrent. The short-row
ones (K = 256, 512) did not. In the stock Q5_K kernel, lane `ix` of a
simdgroup takes blocks `ix, ix + 4, ...` of a row, so with 2 blocks per row
half the lanes idle, and each simdgroup owns a single row. The stock Q8_0
kernel splits a row over 4 simdgroups in runs of 8 blocks, so with 8 blocks
per row 3 of the 4 simdgroups idle. An earlier version of this table counted
8 reads of one cached expert and only concurrent throughput (Q5_K down 113 GB/s,
Q6_K 189 GB/s); the corrected numbers are the ones above.

## 2. Adopted

| Technique | Source | Effect |
|---|---|---|
| Zero-copy weights: Metal buffers over the mmap'd shards | unified memory; ds4 | load = a few mmap calls, no copy of 23 GB |
| Token embedding and the 11.5 GB n-gram (PLE) table stay on the host; only the needed rows are gathered | ds4 research m349 | 11.5 GB never wired for the GPU; 17 rows per token |
| Graph reuse: rebuild only when the shape changes (every 256 tokens in decode); otherwise only the inputs are rewritten | ds4 research | 0.04 ms graph time per token (`Q4_PROFILE`) |
| GPU top-k: only K ≤ 64 candidates read back; the host never touches the 248320 logits | ds4 research m459 | readback 0.001 ms per token |
| Prefill chunks with no output stop after the last token mixer (no last MoE, no head) | this engine | skips 540 MB of head reads per non-final chunk |
| Dense attention while QSA selection is provably all causal keys (≤ 2051 tokens) | the QSA definition | decode at 1.5k context 48.2–49.1 against 44.8–46.1 tok/s with the indexer path; prefill 1536 +4–8% (4 ABBA pairs, *preliminary*) |
| Division by the PLE vocab sizes through magic numbers | Hacker's Delight 10-8, 10-10 | exact for all 64-bit inputs (`tests/test_bits.c`) |
| Rounding, next power of two, float ordering keys | Hacker's Delight 3-1, 3-2, 17-3 | — |
| Arena and ownership conventions | Pointers in C, memory management | no leaks or double frees in the session paths |
| Threadgroup shapes for the short-row mat-vecs (vendored GGML patch 0001, below) | Metalworking pp. 72, 99–105; GVL 1.5.2 | decode +7.4% ± 0.4% (8 ABBA blocks), bit-identical |
| n-gram table I/O: page-cache warmer and 16 parallel row readers (`src/qwen4.c`, below) | ds4 `ds4_engram.c` (antirez) | cold-cache 2048-token prefill: row gather 2.21 s → 0.23 s; cold decode 2.58 → 0.59 ms per token; table resident 2.1 s after load; bit-identical |
| Hyper-connection mixer, decode steps: `1/hc` taken by the F32 mixer norm (a derived copy × 1/4), the SCALE node and `hc_pre`'s scale dropped (`src/qwen4.c`, `build_hc_mix`) | oMLX's compiled HC paths (section 6) | 80 fewer dispatches per token; decode +0.69% ± 0.47% (8 ABBA blocks); bit-identical |
| Hyper-connection mixer: silu applied inside the up mat-vec (vendored GGML patch 0002) | oMLX's compiled HC paths (section 6) | 80 fewer dispatches per token; decode +0.75% ± 0.30% (8 ABBA blocks, `GGML_METAL_SILU_MV=0` against unset); bit-identical |
| Delta-net step of one token in one kernel: q/k norms, gate, recurrence, output norm and gate (vendored GGML patch 0003; `build_deltanet` adds the nodes as one run) | oMLX's block kernels (section 6); Metalworking ch. 15 | 270 fewer dispatches and 140 fewer barriers per token; decode +3.2% ± 0.8% (8 ABBA blocks against the previous GGML build); bit-identical |
| Hyper-connection step of one token in 3 kernels instead of 7: the combine with the next norm, the up mat-vec with the gated sum (vendored GGML patch 0004) | oMLX's fused HC kernels (section 6) | 314 fewer dispatches and 149 fewer stages per token; decode +2.5% ± 1.5% (8 ABBA blocks on a loaded machine, not resolved alone); bit-identical |
| Exact test for nodes that may share a stage: ranges that only touch do not conflict (vendored GGML patch 0005; host code of the Metal backend, no kernel) | every barrier of a decode step classified (`GGML_METAL_GRAPH_DEBUG=3`) | 80 fewer stages per token; decode +4.5% ± 1.1% (8 ABBA blocks on a loaded machine); the same kernels on the same inputs |
| MoE graph order: the shared expert's mat-vecs before the router, the rest of it before the weighted sum (`src/qwen4.c`, `build_moe`) | the backend's reorder stops at SOFT_MAX and ARGSORT | the shared mat-vecs run in the router's stage, and the tail becomes one run of nodes; bit-identical |
| MoE tail of one token in one kernel: weighted sum of the experts, shared expert, combine, norm (vendored GGML patch 0006) | oMLX's third MoE launch (section 6) | 114 fewer dispatches and 75 fewer stages per token; decode +0.2% ± 1.6% (same 8 blocks, not resolved); bit-identical |
| Causal convolution of one token in one kernel: cache + new column, cache update, convolution + silu (vendored GGML patch 0007) | command-buffer timestamps: 8192 one-thread threadgroups per kernel (section 6) | 62 fewer dispatches per token, GPU busy −0.9 ms; decode +6.0% ± 0.3% (10 ABBA blocks); bit-identical |
| TOP_K of the logits over 32 threadgroups instead of one (vendored GGML patch 0008) | command-buffer timestamps: 346 µs on one GPU core (section 6); Metalworking, the cost of serial passes | 346 → 60 µs per token; decode +2.5% ± 0.3% (10 ABBA blocks); the same indices in the same order |
| Attention-layer graph order: each kernel of the indexer keys enters the graph beside a kernel of the attention, the gate's kernels beside the norms and rotations (`src/qwen4.c`, `build_attention`, dense regime) | the stage listing: 13 stages where the longest path is 7 | 60 fewer stages per token (711 → 651), no GGML change; decode +1.17% ± 0.16% (10 ABBA blocks, old against new binary); bit-identical |
| A decode step reaches the GPU after 32 encoded nodes instead of 256, and an unused pass over the graph is skipped (vendored GGML patch 0009, host code of the Metal backend) | the timeline of the GPU's idle time between steps (section 6); Metalworking, the cost of an idle GPU | the GPU's idle time before a step 513 → 330 µs, −193 ± 5 µs over 1778 adjacent pairs of steps; decode +0.98% ± 0.34% (10 ABBA blocks); bit-identical |

Tolerance of the dense regime: it attends over the same keys as the
reference's QSA path. llama.cpp passes `n_kv_max` to flash attention, which
from position 1024 gathers the selected rows and sums them in another order.
Measured against llama.cpp one token at a time over 2225 tokens with fusions
off: KL 4.5e-9, max |Δlogit| 0.004. `--force-qsa` takes the reference's path
and is bit-identical (section 4).

**The hint on batches (2026-12-05).** On a batch the gap was not small. With
`n_kv_max`, Metal attends each query row through its sparse vec kernel; without
it, a batch goes through the dense matrix kernel, which rounds differently.
q4's dense batch against llama.cpp's, fusions off: KL 0.196 on a 322-token
prompt and 0.025 on an image prompt (found while validating images,
`docs/VISION.md`). A batch in the dense regime now passes the reference's hint
(`kpool · n_top + kpool − 1`, with `n_top` from the reference's pool padding)
over the dense causal mask. It still skips the indexer, and it is
bit-identical. Cost, 8 ABBA blocks (pp1024 + tg64, 2 reps each, same session):

| | without hint | with hint | per-block ratio |
|---|---|---|---|
| prefill 1024 | 941.1 tok/s | 911.2 tok/s | 0.970 (0.946–1.068) |
| decode after 1024, hint on decode too | 54.8 tok/s | 53.1 tok/s | 0.969 (0.953–0.986) |

Decoding stays on the dense kernel: on one token the difference is the KL
4.5e-9 above, and the hint would cost 3% of decode. Perplexity on 32 chunks
of the llama.cpp docs moved from 4.2787 to 4.2820, against llama.cpp's
4.2941 (fusions on in both, so not bit for bit; section 4).

### Short-row mat-vecs (GGML patch 0001)

The user chose, on 2026-12-04, to allow Metal kernel changes inside the
vendored GGML (AGENTS.md rule 2). The change is
`third_party/ggml/patches/0001-metal-short-row-mat-vec.patch`, recorded in
`VENDORED.txt`. `GGML_METAL_MV_TUNE=0` turns it off at run time.

- **Q5_K, 1 or 2 super-blocks per row** (down experts K = 512, some hc up
  K = 256). A packed kernel gives the idle lanes work: lane `ix` takes block
  `ix % nb` of row group `ix / nb`, so 4/nb groups of rows share a simdgroup.
  Each lane runs the stock per-lane code on its block. Before the stock
  `simd_sum`, each group's partial sums move to the stock lanes through
  `simd_shuffle`, which is exact. The other lanes hold zero, as in the stock
  kernel. Every row therefore reduces the same values in the same lanes.
  Chosen shapes: 4 rows per group and 2 simdgroups for K = 512
  (54.3 → 29.9 µs); 1 row per group and 2 simdgroups for K = 256
  (22.6 → 12.1 µs).
- **Q8_0, at most 8 blocks per row** (hc up K = 256). 4 rows and 1 simdgroup,
  where the stock kernel uses 2 rows and 4 simdgroups. The 3 dropped
  simdgroups only ever added exact zeros through threadgroup memory
  (20.5 → 11.1 µs).

Shapes tried, chained µs (two passes each; all bit-identical):

| Case | Stock | Tried |
|---|---|---|
| down experts Q5_K, K = 512 | 1×2: 54.3 | 2×2 51; 2×4 52; 4×2 40.5; 8×2 40.5; 4×4 41.5; 8×4 42; 2×8 52; 4×8 44; packed 1×2 36.4, 2×2 34.9, **4×2 29.9**, 4×1 30.1, 4×4 31.1, 1×4 36.4, 2×4 35.5 |
| hc up Q8_0, K = 256 | 2×4: 20.5 | 1×1 19.3; 2×1 12.1; **4×1 11.3**; 8×1 14.4; 4×2 13.6; 8×2 17.1 |
| hc up Q5_K, K = 256 | 1×2: 22.6 | 4×2 22; 8×2 23; packed **1×2 12.1**, 1×1 13.9, 2×2 13.9, 4×2 13.2, 1×4 12.7 |
| down experts Q6_K, K = 512 | 2×2: 33.2 | 1×4 42; 4×2 33.4; 4×4 34.3; 2×4 32.2; 2×8 32.6; 4×8 34.5: no gain, kept stock |
| down shared expert Q8_0, K = 512 | 2×4: 10.2 | 1×2 11; 2×2 11.6; 4×2 10.5; 8×2 9.8: within noise, kept stock |
| up experts Q4_K / Q5_K, K = 2048 | 2×2 / 1×2 | Q4_K 4×2, 2×4, 4×4 within ±0.5 µs; Q5_K 4×2 −1 µs (noise level): kept stock |
| Q8_0, K ≥ 2048 (1 row, 4 simdgroups) | 2×4 | hc down 17.0 → 16.5, `ssm_out` 38.1 → 40.4, `attn_qkv_gate` 76 → 78: kept stock |

(Shape = rows per simdgroup × simdgroups per threadgroup; "packed" counts rows
per group.)

The bitwise check is `dispatch_bench check` on all 15 model shapes against
`GGML_METAL_MV_TUNE=0`. On top of it: `tools/compare.sh` PASS
(bit-identical to llama.cpp), and with Metal fusions on, 2225 tokens one at a
time give logits bit-identical to the stock kernels.

End to end, `q4 --bench --bench-pp 512 --bench-tg 128`, the same binary with
`GGML_METAL_MV_TUNE=0` (A) and unset (B), 8 ABBA blocks:

- Decode: 52.23 → 56.09 tok/s, **+7.39% ± 0.40%** (standard error of the
  per-block ratios; every block +5.8% to +9.7%).
- Prefill 512: −0.39% ± 0.15%. A 512-token batch runs only two of the new
  kernels (the final token's hc up), and those are faster. The prefill
  difference is therefore not a kernel effect. It may be the GPU running
  hotter after the faster decode runs; this is not verified.

An intermediate version, Q5_K at 4×2 unpacked plus Q8_0 at 4×1, measured
+5.82% ± 0.34% over 8 blocks. The packed Q5_K kernel adds the rest.

### n-gram table I/O (`src/qwen4.c`)

The n-gram (PLE) table is 160M rows of 72 bytes (IQ4_NL, 11.5 GB) in its own
shard, mapped and never wired for the GPU. A token needs 16 rows spread over
the whole table, gathered on the host before the graph runs. A row the page
cache holds costs a memory read. A row it does not hold costs a page fault and
an SSD read of a 16 KB page: median 108–112 µs, p90 131–141 µs on the
M2 Max's internal SSD (`mincore` + first touch, after `msync(MS_INVALIDATE)`).
Benchmarks that reuse the same prompt never see this cost; a new prompt after
a reboot, or after other files pushed the table out, does.

ds4 keeps its Engram tables (95–189 GiB) on disk in every mode. It reads rows
with `pread` on an uncached descriptor, deduplicates and sorts them, spreads
them over 16 readers, starts the reads while layer 0 encodes, and warms the
page cache with sequential reads when the tables fit in memory. q4 adopts the
two parts that matter for an 11.5 GB table:

- **Warmer.** After load, 4 threads at utility QoS read the table
  sequentially in 8 MB `pread` chunks; the data is discarded, the reading
  fills the page cache, which the mapping shares. It runs when model + table
  + 16 GiB fit in physical memory (`--ple-warm auto`, the default), and stops
  when `kern.memorystatus_vm_pressure_level` reports warning or critical. The
  pages stay clean and reclaimable. Measured: 11.52 GB in 2.1 s (5.6 GB/s),
  then 100% resident. `--bench` and `--ppl` wait for it so that it does not
  share their time.
- **Readers.** A pool of 16 threads (the caller is one) gathers a batch's
  rows in contiguous parts, so the page faults of cold rows overlap. While the
  table may be cold every batch goes to the pool; once the warmer has read
  the whole table, batches under 256 rows (a decode step's 16) stay on the
  caller, where they take ~0.05 ms.

The bytes gathered are the same either way, so the logits are bit-identical
(`tests/test_ple_io.c`; and the last-token logits of a 2048-token prefill
compared with `cmp` across all the modes below).

Host time spent filling the inputs, from `Q4_PROFILE` (2048-token prefill of
technical prose in 4 chunks of 512, table evicted before each cold run,
3 rounds; GPU compute for the same prefill: 2.13–2.16 s):

| Mode | Input time, 2048-token prefill |
|---|---|
| cold, serial (before) | 2175–2275 ms |
| cold, 8 readers | 371–376 ms |
| cold, 16 readers (default) | 226–246 ms |
| cold, 32 readers | 315–383 ms |
| cold, warmer + 16 readers (the default from a cold start) | 225–408 ms |
| warm, serial | 31–34 ms |
| warm, 8 readers | 15–17 ms |

Decode from a cold table (4-token prompt, 128 tokens, input time per step):
serial 2.58 ms, 8 readers 1.07 ms, 16 readers 0.59 ms; warm 0.05 ms. The GPU
step is 18.4 ms, so a cold serial gather cost 14% of decode until the rows
touched so far were cached.

End to end with a warm table (`--bench`, 8 ABBA blocks, A = `--ple-readers 1`,
B = default): decode is the same code path (a warm 16-row step stays on the
caller), and the warm prefill gather saves ~4 ms per 512-token chunk, ~0.7%
expected. The clean blocks (1, 3, 4) give decode B/A +0.03%, +0.84%, −0.01%
and prefill +0.58%, +2.34%, +1.31%. Blocks 5–8 ran while other processes
(Flutter tests) loaded the machine, decode falling to 36–45 tok/s, and are
discarded. Verdict: no regression; the warm-table gain is below the noise.
The gain is in cold-cache runs, measured above.

Not adopted from ds4: `F_NOCACHE` reads (the page cache is what makes the
table fast here, and it fits), and overlapping the reads with layer 0 (it
needs the graph split in two; with the warmer it only matters for the first
seconds after load).

## 3. Rejected

**Folding the hyper-connection constants into weights** (162 fewer dispatches
per token). The idea was to fold `1/hc` after the down projection into the F32
mixer norm, and `2·sigmoid` into the block outputs: `ssm_norm` × 2, the fp16
`d` scales of `attn_v` and of the shared expert's down projection × 2, and a
×2 inside the fused top-k MoE kernel. Powers of two commute with rounding.

- *Speed (3 ABBA pairs, preliminary):* fold 51.04 / 49.13 / 48.56 against
  no-fold 51.97 / 51.54 / 48.69 tok/s, with thermal drift larger than any
  difference. The expected gain, 162 × ~2 µs ≈ 1.6%, is below the noise.
- *Exactness:* not bit-identical (KL 2e-9). The Metal kernels contract to FMA
  and convert activations to f16 in `mul_mm`, so scaling by a power of two
  stops commuting at the last bit.
- *Decision:* reverted. Removing tiny dispatches is not where the time goes
  (section 1).
- *Revisited (2026-12-05):* the `1/hc` fold alone, on decode steps only, is
  exact and is adopted (section 2). On one token the down mat-vec reads its
  input in F32, so scaling the input by a power of two scales every product
  and partial sum exactly. The batch path (`mul_mm`, F16 input) and the
  `2·sigmoid` folds (FP16 `d` scales) keep the plain graph.

## 4. Validation

`tools/compare.sh MODEL [CORPUS]` runs these checks against llama.cpp. All pass
on the model above:

| Check | Result |
|---|---|
| Tokenizer, `tests/prompts/*.txt` (ASCII, Latin with whitespace runs, code with special tokens, CJK/Arabic/Devanagari/emoji) | identical token ids |
| Last-token logits, one token at a time, `GGML_METAL_FUSION_DISABLE=1` | bit-identical on all 5 prompts |
| QSA sparse path: 2225 and 2300 tokens, chunks of 512 and one token at a time, `--force-qsa`, fusions off | bit-identical |
| Last-token logits, the 5 prompts concatenated twice (322 tokens) in one batch, fusions off | bit-identical (since the batch hint, section 2) |
| Images through the vision projector: token layout, embeddings, logits (`docs/VISION.md`) | identical, bit-identical, bit-identical |
| Perplexity, 32 chunks of 512 (8160 scored tokens) of the llama.cpp docs | q4 4.2820 ± 0.115 (4.2787 before the batch hint), llama.cpp 4.2941 ± 0.115 |
| q4 perplexity with prefill chunks of 256 instead of 512 | 4.2820, identical: the `mul_mm` kernels reduce over K in the same order for any batch |

Why the default settings are not compared bit for bit:

- **Kernel fusion.** ggml-metal reorders every graph for concurrency, then
  fuses runs of adjacent ops. The two engines build equivalent graphs in a
  different node order. In q4, an `RMS_NORM` of the PLE lands inside the 8-way
  weighted expert sum and splits its `MUL+ADD×7` fusion. That kernel contracts
  to FMA, so the sum rounds differently in the last bit.
- **Router near-ties.** Two experts can be within 1e-5 relative probability:
  at position 417 of one test text, experts 201 and 122 of layer 15 differ by
  7.6e-6. A last-bit difference then picks another expert, and the logits
  drift (KL up to 1e-2 after a few hundred tokens). llama.cpp does the same
  against itself: on that text, its fused and unfused runs differ by rms
  0.43 in the logits, more than it differs from q4. Perplexity is the check
  that is robust to this.
- **Batch shape.** One token goes through mat-vec kernels with f32
  activations; a batch goes through mat-mat kernels that round activations to
  f16. llama.cpp one-token-at-a-time against its own batch of 512: KL 0.39 on
  a 47-token prompt.

## 5. Open, by expected gain

1. **Mat-vecs with few rows or long rows** — *mostly withdrawn.* This item
   stood on the `mv` table before its padding was subtracted (section 1) and
   read 1.3 ms per token. Measured in place: hc down/inject 12.2 µs against
   6.5 µs of bytes (80 per token), router 10.8 against 6.0 (40), `ssm_out`
   35.4 against 25.5 (30). That is 0.95 ms above the bytes, but 3 to 6 µs of
   every mat-vec is its fixed cost (section 6, the sweep), which a row split
   over more simdgroups (split-K) does not remove. What is left for split-K
   is perhaps a third of that (an estimate, not a measurement), for a change
   in the order of the sums that would need a tolerance from the user.
2. **MTP speculative decoding** — *built on 2026-12-09 as `--mtp`*
   (section 13). The GGUF ships the MTP block. If the acceptance rate is α,
   a step yields 1 + α tokens for about the cost of a two-token
   verification plus one MTP layer and the head. The DeltaNet state must be
   checkpointed for rejected drafts. What is open there now is the cost of
   the two-token pass.
3. **Requantizing the Q8_0 tensors** — *available as an option* (section 9):
   `tools/requant` writes a copy with the five large Q8_0 groups as Q6_K,
   3.24 → 2.81 GB per token, decode +6.9% at 1024 tokens for a perplexity
   within the model's own rounding (+0.16% ± 0.22%). It changes the model's
   arithmetic, so the file is the user's to make and to use; the engine is
   exact on either. Fewer bits (Q5_K, or Q4_K for the experts' down
   matrices) cost resolvable perplexity for no speed.
4. **Chunked DeltaNet prefill** (compact WY / UT transform, GVL 5.1,
   Algorithm 5.1.2 and P5.1.5–6). GGML's `gated_delta_net` runs the recurrence
   token by token in prefill too. Measure its share of prefill first (Amdahl).
5. **Overlap the n-gram gather with layer 0.** Split the graph before the
   PLE layer, compute layer 0 while the readers fetch, as ds4 does. Only cold
   rows gain (≤ 0.59 ms per decode step, ~60 ms per 512-token chunk), and the
   warmer leaves none after ~2 s. Low priority on machines where the table
   fits in memory.
6. **Fusion parity with llama.cpp**: emit the MoE nodes in the reference's
   order so that the default fused runs are bit-identical too. Correctness
   tooling only, no speed gain.
7. **Images in chat** (`docs/VISION.md`). Encoding costs 360 ms for 300
   tokens and 11.7 s for a 4056-token photo, since ViT attention is quadratic
   in the patches. Exact options, by expected gain: (a) encode an attached
   image in a background thread as soon as its path is in the line, while
   the user is still typing; (b) cache embeddings by a hash of the file's
   bytes, so the same image sent again costs nothing (bounded by memory);
   (c) lower the batch hint's cost on prefill (3%, section 2) with an exact
   kernel choice. An opt-in cap on image tokens (llama.cpp's
   `--image-max-tokens`) would be the big gain for large photos, but it
   changes what the model sees, so it is the user's choice.
8. **The GPU's idle time between decode steps** — *adopted*: GGML patch 0009
   (section 6, "The GPU's idle time between steps") took it from 513 to
   330 µs per step, and the first layer ahead of time (section 10) fills what
   was left with the next token's layer 0. The rest of this item is how it
   stood before section 10. What is left is the round trip to the host that
   sampling needs:
   about 105 µs from the end of the GPU's work to the host running again,
   30 µs of host work, 57 µs to encode the first command buffer, and 108 µs
   from its commit to the GPU starting. The first and the last are outside
   the engine (section 9: an event-wait starts the GPU 21 µs sooner than a
   commit, and a smaller first buffer gains nothing). Encoding the first
   command buffer during the previous step would remove 43 to 57 µs (0.3 to
   0.4%); it needs a new entry point in the backend and a test that the
   graph has not changed since.

## 6. Comparison with oMLX

oMLX 0.8.5 (jundot/omlx, MLX 0.32.5, its own Qwen4-Exp model for mlx-vlm and
native kernels) with `mlx-community/Qwen4-35B-A3B-oQ4e-mtp` (35.2 GB with the
n-gram table, 4.80 bits per weight in the backbone, MTP head). Apple M2 Max,
2026-12-05, one engine loaded at a time.

**Throughput**, 4 ABBA blocks (q4, oMLX, oMLX, q4, ...). q4 runs `--bench`
(synthetic prompt). oMLX runs its own benchmark (Python code prompt, decode of
129 tokens instead of 128, because at 128 it posts the results to omlx.ai).
Values are block minimum to maximum, in tok/s.

| | q4 | oMLX, MTP off | oMLX, MTP on |
|---|---|---|---|
| prefill 1024 | **934–943** | 773–830 | 817–821 |
| prefill 4096 | 842–854 | **845–863** | 833–837 |
| prefill 16384 | 780–803 | **813–815** | 744–785 |
| decode after 1024 | 54.9–57.3 | 74.9–76.0 | **85.2–91.7** |
| decode after 4096 | 50.4–50.9 | 72.7–73.5 | **74.0–80.5** |
| decode after 16384 | 47.9–48.1 | 70.1–70.9 | 78.3–98.8 |

Means: oMLX without MTP decodes 36% (1024), 44% (4096) and 47% (16384)
faster. q4 prefills 15% faster at 1024, then 1% and 3% slower. MTP at 16384 is
inflated because oMLX's benchmark repeats its corpus to fill the prompt.

**After GGML patches 0003–0008 and the attention graph order** (later the same
day; 4 blocks of q4, oMLX, oMLX, q4 at 1024 tokens of context, q4 twice per
cell, oMLX with MTP off and on in each cell):

| | q4 | oMLX, MTP off | oMLX, MTP on |
|---|---|---|---|
| prefill 1024 | **955–967** | 843–861 | 835–842 |
| decode after 1024 | 67.2–69.6 | 77.0–77.5 | **82.8–92.9** |

Means: 67.9 against 77.3 tok/s. oMLX without MTP is now 13.8% faster (1.131
to 1.147 per block), down from 36%, and 32% faster with MTP. q4 prefills 13%
faster. A step is 14.7 ms against 12.9 ms. What separates them is at the end
of this section ("What is left").

**Chat**, greedy, reasoning off, 512 tokens, two runs each. Decode tok/s, and
for the 13183-token document its prefill:

| Prompt | q4 | oMLX, MTP off | oMLX, MTP on |
|---|---|---|---|
| C hash map (71 tokens) | 54.0, 55.7 | 76.1, 76.4 | 91.5, 94.5 |
| cache hierarchy (81 tokens) | 55.3, 55.7 | 76.0, 76.0 | 90.7, 91.6 |
| summary of `build.md` (13183 tokens) | 48.4, 48.4 | 69.1, 70.4 | 78.9, 79.7 |
| its prefill | 763, 764 | 741, 756 | 768, 769 |

oMLX's MTP is lossless: its greedy text with MTP equals its greedy text
without MTP on all three prompts. Its depth adapts to the acceptance rate
(57–78% on these prompts).

**Quality.** Perplexity on the same token ids (`q4_tokenize` without special
tokens), 32 chunks of 512, scored like `llama-perplexity`:

| Engine and checkpoint | Perplexity |
|---|---|
| q4, UD-Q4_K_M | 4.2820 ± 0.115 |
| oMLX model (mlx-vlm forward), oQ4e | 4.2798 ± 0.115 |
| llama.cpp, UD-Q4_K_M | 4.2941 ± 0.115 |

**Memory.** oMLX peaks at 35.8–37.5 GB, with the n-gram table resident; its
SSD offload brings the weights to 22.4 GB. q4's maximum RSS is 24–28 GB. The
weights are file-backed and the rest of the n-gram table sits in the
reclaimable page cache.

**Where oMLX's decode lead comes from.** It is not the bytes: oQ4e reads
about 2.92 GB per token (`in_proj_qkv` stays at 8 bits, the head at 6 bits),
against q4's 3.24 GB (section 1). That is 10% fewer bytes, about 0.9 ms at the
read roof. oMLX's step is 13.2 ms against a floor of about 8.2 ms. q4's is
17.9 ms against about 9.1 ms. So about 3.8 ms of the 4.7 ms gap is kernel
efficiency and dispatches.

When oMLX loads Qwen4 it reports:
- 84 compiled decode paths for the hyper connections (`mx.compile`, which
  fuses element-wise chains into one kernel);
- a fused router top-k;
- a fused routed-expert decode kernel;
- a fused MoE weighted sum.

This is the measured case for section 5, item 1, and for fusing the
hyper-connection element-wise chains. The latter is not the dispatch removal
rejected in section 3, which kept the same kernels.

### oMLX's levers in q4 (2026-12-05)

**Two are already in place.** GGML fuses the router (`TOPK_MOE`: soft_max,
top-k, get_rows and the weight normalisation in one kernel) and the weighted
sum of the experts (`MOE_REDUCE`). Both fire on every q4 decode step.

**Upper bounds first.** A temporary switch in `src/qwen4.c` deleted the ops
a fusion would remove. The numbers it gives are wrong, but the time it saves
is the most that fusion could save. Decode tg128 after pp64, 4 ABBA blocks of
2 runs, 8 samples per variant:

| Ops removed | Dispatches per token | Decode vs baseline |
|---|---|---|
| HC mixer: SCALE(1/hc) and silu, both mixers | 160 | +1.9% |
| DeltaNet: softplus·a gate and sigmoid(z) output gate | 120 | −2.1% (noise) |
| MoE: the SwiGLU, with gate and up still computed | 40 | +0.2% |

This bounds the GLU alone, not oMLX's fused expert decode, which is wider
(below). Gate and up already run concurrently, and the GLU between them and
down costs 40 short dispatches. A first run of the MoE row passed the gate output straight to down,
so the up mat-vec was never computed; that gave +4.0%, and the number is
discarded.

**What was done for the HC mixer.** The chain was RMS_NORM·w, then the down
mat-vec, SCALE(1/hc), silu, the up mat-vec and `hc_pre`. Both element-wise
nodes are now gone on decode steps, without changing a bit:
- *SCALE* (q4): on one token the mixer norm takes a load-time copy of its
  weight times 1/hc (1/4: exact for these normal F32 weights, checked
  element by element at load). The down mat-vec then yields the scaled
  values directly, and `hc_pre` takes 1/hc from its input instead of its own
  scale. Powers of two commute with every rounding of these F32 kernels. The
  batch path keeps the SCALE node, because `mul_mm` rounds its input to F16,
  where a scaled small value can become subnormal.
- *silu* (GGML patch 0002): a new fusion entry, UNARY(silu) + MUL_MAT. On
  one token, in patch 0001's Q8_0 `_r4` shape, the mat-vec reads the silu
  input and applies the unary kernel's expression to each value as it loads
  it; the rest is the stock Q8_0 mat-vec.
  `tools/dispatch_bench check` covers inputs up to |x| < 100. Its outputs
  are equal under four settings: fused, `GGML_METAL_SILU_MV=0`,
  `GGML_METAL_FUSION_DISABLE=1` and `GGML_METAL_MV_TUNE=0`.

Check against the previous build: `--batch 1` logits on the five validation
prompts are equal bit for bit, with fusions on and off, and so are 400
greedy tokens. The decode graph goes from 4524 to 4444 nodes. Per token, dispatches
go from 2066 to 1905 and barriers from 1346 to 1185 (`GGML_METAL_GRAPH_DEBUG`).
Decode gains: +0.69% ± 0.47% for the SCALE fold, +0.75% ± 0.30% for
patch 0002, each from 8 ABBA blocks (standard errors).

**Where the rest of the gap is.** Command-buffer timestamps (a profiling
copy of GGML in the scratchpad, not in the tree) give, per decode token:

- GPU busy 17.27 ms of a 17.29 ms span, with 0.013 ms of gaps between
  command buffers. The GPU never waits for the CPU encoder inside a step.
- 0.54 ms of idle GPU between steps: the host samples, writes the inputs,
  and encodes the first 257-node command buffer (0.33 ms) before the GPU
  starts. With a 32-node first buffer the idle time is 0.34 ms, worth about
  +1% (3 of 4 ABBA blocks +0.9% to +1.3%, the fourth disturbed). This is
  host code in GGML's Metal backend, not a kernel, so AGENTS.md rule 2 did
  not cover it then. It is now GGML patch 0009, at the user's request: "The
  GPU's idle time between steps", below.
- Mat-vec latency on the model's shapes. GGML is from `dispatch_bench mv`
  (chained). MLX is from `mx.quantized_matmul` and `gather_qmm` on random
  weights in oQ4e's formats, over 40 layers of distinct weights, median
  µs per layer. The comparison is rough, but it does not favour MLX:

  | Pair of mat-vecs | GGML (q4's types) | MLX (oQ4e's types) |
  |---|---|---|
  | HC down 8192→260 + up 256→8192 | 16.7 + 15.6 = 32.3 µs (Q8_0) | 46.9 µs (8-bit) |
  | 8 experts up 2048→512 + down 512→2048 | 21.1 + 30.6 = 51.7 µs (Q4_K, Q5_K) | 65.1 µs (4-bit) |
  | `ssm_out` 4096→2048 | 38.0 µs (Q8_0) | ≈ 34 µs (8-bit, half of a 68.7 µs pair) |

So oMLX's lead is not faster mat-vecs or a starved GPU. What is left is the
count of small dependent kernels: 1905 dispatches per q4 decode step, with
1185 barriers. `mx.compile` fuses whole element-wise chains for every
layer shape at once. GGML needs one hand-written, bit-checked fusion per
pattern, and each removes 80 dispatches or fewer for about 0.7%.

**What oMLX's kernels fuse** (its source, read 2026-12-05:
`omlx/patches/mlx_vlm_qwen4_exp_compat/.../hc_fused.py` and
`omlx/patches/qwen35_moe_routed_decode.py`). These are hand-written Metal
kernels, not just `mx.compile`, and each covers a whole block:
- *HC mixer, decode:* two launches. The first does the per-stream norm, the
  down and inject projections and the activation; the second does the up
  projection and the stream mix. The previous block's residual write
  (q4's `hc_post`) happens inside the next norm. In q4 the mixer is RMS_NORM·w,
  the down mat-vec, the up mat-vec and `hc_pre`, plus `hc_post` with its
  sigmoid and scale.
- *MoE, one token:* three dependent launches. The first is the router gemv.
  The second does gate+up with the SwiGLU epilogue for the selected experts
  and the shared expert, plus the shared-expert gate row, with softmax and
  top-k recomputed inside. The third does down plus the weighted sum plus
  `sigmoid(gate)·shared`. In q4 the same block takes about 8 barrier-
  separated steps.
- Attention layers have their own fused projections, q/k norm with MRoPE,
  and SDPA with the gate (`attn_fused.py`).

Each dependent dispatch costs at least 2.04 µs on the M2 Max
(`dispatch_bench`, trivial ops), before the ramp-up and tail of a short
mat-vec.

### Block timings, and the delta-net step (GGML patch 0003, 2026-12-05)

**Measured per block, not estimated.** q4: a temporary switch removed one
block type from the decode graph and the saved time was read off (8 samples
per variant, tg128). oMLX: its blocks chained on one token with its decode
patches applied, pipelined with `mx.async_eval`
(`mlx_comp_bench.py`, kept in the scratchpad, not in the tree). The oMLX
block times sum to about 15% more than its 13.2 ms step, so read them as
upper bounds.

| Block, per token | q4 | oMLX |
|---|---|---|
| Delta-net layers (30) | 5.74 ms | 4.3–4.8 ms |
| Attention layers (10) | 1.79 ms | 1.19 ms |
| MoE blocks (40) | 5.14 ms | 5.36–6.17 ms |
| Hyper-connection mixers (80) | about 3.2 ms with `hc_post` | 2.6–2.8 ms |
| Head | 540 MB read | 413 MB read |

So the MoE is not where q4 loses: its stock kernels are level with oMLX's
fused routed decode, and an oMLX-style MoE in three launches was dropped
before any code was written. The gap is in the delta-net (about 1.3 ms), the
attention layers (0.6 ms), the mixers, the bytes of the head, and 0.54 ms of
idle GPU between steps.

**Patch 0003** runs one token of a delta-net layer, from the q/k norms to the
gated output norm, as one kernel: 14 nodes that were 10 dispatches. The
recurrence alone was never the problem (16.8 µs per layer chained, 250 GB/s,
`dispatch_bench gdn`); the nine small kernels around it were.

Two things had to be found on the way:
- *The packing cut the group.* `ggml_metal_fusion_max` chains patterns back
  to back and then cut the raw span at `GGML_METAL_FUSION_MAX`. SSM_CONV + silu
  chained in front of the step made the span too long, the last MUL fell out
  of the packed group, and the reorder moved an unrelated SCALE in front of
  it. The function now stops before a pattern that does not fit.
- *Fast math reorders products inside one kernel.* The first version differed
  from the stock kernels by 1 ulp in a third of the output norm's values. The
  stock kernels were measured on their outputs (candidate expressions
  evaluated in float32 on the CPU against the GPU's bits, all 4096 values):
  RMS_NORM + SCALE computes `x*(scale*args.scale)`, with the constant hoisted
  out of its loop, and RMS_NORM + MUL computes `(x*scale)*f0` as written. The
  same source line in the fused kernel had compiled to `(x*f0)*scale`. The
  fused kernel now writes the first form out and puts a barrier inside the
  second. `tools/dispatch_bench check` has the case ("gdn step").

Method note: the first CPU model of the test inputs was wrong because C
contracts `frand()*scale + offset` into an fma. Model inputs taken from the
dump are safe; inputs recomputed on the CPU must use the same contraction.

Checks: `--batch 1` logits on the five validation prompts, the batch and 300
greedy tokens equal the previous build bit for bit, with the switch on and
off; `tools/compare.sh` PASS; `make test` passes. Per token, dispatches go
from 1905 to 1635 and barriers from 1185 to 1045.

Speed, tg128 after pp64, against the GGML build before the patch (loaded from
a second build through `DYLD_LIBRARY_PATH`), A B B A on a quiet machine:
**+3.2% ± 0.8%** over 8 blocks (median +2.7%, 7 of 8 positive; 55.3 against
57.1 tok/s). Two earlier runs with other load on the machine agree: +2.6% ±
1.5% (8 blocks of A B C C B A, C = the patch with `GGML_METAL_GDN_STEP=0`)
and +3.0% ± 0.9% (4 blocks). All 20 blocks: +2.9% ± 0.7%. C against A, the
packing change alone: +1.0% ± 0.9%, not significant.

**Stages left per decode token** (a stage is a set of kernels with a barrier
before the next; `GGML_METAL_GRAPH_DEBUG=2`):

| Section | Dispatches | Stages | Stages per block |
|---|---|---|---|
| MoE (40) | 742 | 372 | 9.3 |
| Hyper-connection mixers (80) with `hc_post` | 350 | 347 | 4.3 |
| Delta-net layers (30) | 270 | 166 | 5.5 |
| Attention layers (10) | 260 | 148 | 14.8 |
| Head | 9 | 9 | |

Patch 0003 bought about 3.2 µs per barrier removed. Metalworking ch. 25
gives the prior for what to try next: fusions across operations transfer,
hand-written mat-vec and attention kernels lose to tuned stock ones. So the
mat-vec inner loops stay as they are, and the next candidates fold small
kernels into their neighbours:
1. `hc_post` with the next mixer's norm (80 stages);
2. `hc_pre` as the epilogue of the up mat-vec (80 stages);
3. the delta-net convolution (CONCAT, CPY, SSM_CONV + silu) as the epilogue of
   the `qkv` mat-vec (60 stages, 90 dispatches);
4. the small kernels of the attention layers.

### The mixer step, exact ranges and the MoE tail (GGML patches 0004–0006, 2026-12-05)

Candidates 1 and 2 above are **patch 0004**. The mixer of one token was 7
kernels: sigmoid, SCALE and `hc_post` of the combine, the norm, the down
mat-vec, the silu + up mat-vec, `hc_pre`. It is now 3: combine + norm, down
mat-vec, up mat-vec + gated sum. The norm was not folded into the down mat-vec
and the GLU not into the experts' down mat-vec: every threadgroup of the
mat-vec would have to recompute them.

- *The combine + norm kernel* has one threadgroup per stream and one thread
  per float4, the lanes of the stock norm. The stock `hc_post` line
  (`x*post + residual`) compiles to an fma, so the fused kernel writes one.
- *The up mat-vec* computes the four gates of one output value in one
  simdgroup (4 rows, as patch 0001 shaped it) and ends with the gated sum.
- *GGML's subgraph check and views.* `ggml_can_fuse_subgraph_ext` rejects a
  view of a tensor outside the pattern unless its buffer is marked as weights.
  The reshape of the norm weights is such a view (q4's derived weights are in
  an unmarked buffer), so the first version never fused, while every hash
  still matched. The debug listing showed it. The checks now pass only the
  computed nodes to the subgraph test and look at the views themselves. A
  fusion is checked twice from now on: equal outputs, and "fuse N ops" in the
  listing.

In isolation (`dispatch_bench hc`, 80 mixers chained) a mixer goes from 34–38
to 25–26 µs. Per decode token, dispatches go from 1633 to 1319 and stages
from 1043 to 894.

**Patch 0005** is one comparison. The backend puts a barrier before a node
whose memory ranges conflict with those of the current stage. The ranges are
half-open, and the stock test (`p1 >= p0` of the other range) also reports a
range that ends exactly where the other begins. The allocator packs tensors
back to back. Classifying every barrier of a decode step by the message
`GGML_METAL_GRAPH_DEBUG=3` prints for it:

| Why a stage starts | Stock test | Exact test |
|---|---|---|
| A source was written in the current stage (a real dependency) | 719 | 750 |
| A range only touches a neighbour | 92 | 0 |
| The output reuses memory the current stage reads or wrote | 86 | 67 |
| Stages | 897 | 817 |

The 92 were the shared expert's two mat-vecs, the routed experts' gate and up
mat-vecs, and the like: independent mat-vecs that ran one after the other.
The 67 left are not worth an allocator change: the nodes they delay are not
on the longest path of their block. This is host code of the Metal backend,
not a kernel. AGENTS.md rule 2 was extended on 2026-12-05 for patch 0009,
which decides when the kernels reach the GPU; this patch decides which may
run without a barrier between them, and the user has not ruled on it yet.

**Graph order** (`src/qwen4.c`, `build_moe`; no GGML change). The backend's
reorder looks ahead for nodes that can join the current stage, but stops at
the first op outside its list, and the routing nodes (SOFT_MAX, ARGSORT) are
outside it. The shared expert's three mat-vecs read the same input as the
router, so they are added to the graph before it and run in its stage. The
rest of the shared expert is added before the weighted sum, which leaves the
sum, the shared expert's MUL and ADD and the combine as one run of nodes.

**Patch 0006** computes that run in one kernel: the weighted sum of the 8
routed experts, `shared*gate` added, then the combine + norm of patch 0004. 15
nodes that were 4 dispatches in 3 stages. The block output is the same for
the four streams, so each of the four threadgroups computes it for itself: 8
products per value, read from 64 KiB. A MoE block of one token is now 6
stages, the length of its longest path:

    router | shared gate, up, gate row        4 mat-vecs
    top-k and weights
    routed gate | routed up | shared GLU, sigmoid
    routed GLU | shared down
    routed down
    tail: weighted sum, shared expert, combine, norm

The first version returned wrong values, some of them NaN. It asked for 64
KiB of threadgroup memory, a threadgroup may have 32, and Metal reported
nothing: the kernel read zeros. The "moe tail" case of `dispatch_bench check`
showed it in one run. Patch 0004's kernel had the same factor of four (32.9
KiB asked for, 8.2 used) and worked by 160 bytes of luck; it is corrected in
its patch. Per decode token, dispatches go from 1319 to 1205 and stages from
817 to 742.

Checks for the three patches and the graph order: `--batch 1` logits on the
five validation prompts, the batch and 300 greedy tokens equal the build
before patch 0003 bit for bit; `dispatch_bench check` is equal under every
switch; `tools/compare.sh` PASS; `make test` passes.

**Speed**, decode tg128 after pp64. One build, and the arms are the run-time
switches: A0 sets `GGML_METAL_GDN_STEP=0 GGML_METAL_HC_STEP=0
GGML_METAL_RANGE_EXACT=0 GGML_METAL_MOE_TAIL=0`, and A3 to A6 drop one switch
at a time in patch order. The graph order is in every arm. 8 blocks of A0 A3
A4 A5 A6 A6 A5 A4 A3 A0, two runs per cell. The machine was running other
jobs (eight or more processes at full CPU), so the errors are two to three
times those of a quiet machine:

| Arm | tok/s | Against the arm before |
|---|---|---|
| A0: patches 0001, 0002 | 51.64 | |
| A3: + 0003, the delta-net step | 53.88 | +4.39% ± 1.18% (median +3.84%, 7 of 8 blocks positive) |
| A4: + 0004, the mixer step | 55.19 | +2.46% ± 1.48% (median +2.59%, 5 of 8) |
| A5: + 0005, exact ranges | 57.59 | +4.46% ± 1.07% (median +4.06%, 7 of 8) |
| A6: + 0006, the MoE tail | 57.66 | +0.24% ± 1.61% (median +0.56%, 5 of 8) |
| A6 against A0 | | **+11.78% ± 1.29%** (median +11.88%, 8 of 8) |

0004 and 0006 are not resolved on their own at this noise. 0005 is the
cheapest change of the four and one of the two largest: the 80 stages it
removes were mat-vecs waiting for mat-vecs.

**Stages left per decode token:**

| Section | Dispatches | Stages | Stages per block |
|---|---|---|---|
| MoE (40) with its tail | 432 | 220 | 5.5 |
| Mixers (80): down mat-vec, up mat-vec + gated sum, and the attention-side combine | 310 | 226 | 2.8 |
| Delta-net layers (30) | 210 | 144 | 4.8 |
| Attention layers (10) | 240 | 140 | 14 |
| Head | 9 | 9 | |
| Other: the first combine, the n-gram embedding | 4 | 3 | |
| Total | 1205 | 742 | |

**A mat-vec stage costs its bytes plus 3 to 6 µs.** `dispatch_bench sweep`
times one chained Q8_0 mat-vec against its shape (µs per link of a 400-link
chain; in brackets the time its bytes take at 350 GB/s):

| K \ M | 64 | 256 | 1024 | 4096 | 16384 |
|---|---|---|---|---|---|
| 256 | 3.3 (0.0) | 3.6 (0.2) | 4.3 (0.8) | 7.1 (3.2) | 16.4 (12.7) |
| 512 | 3.0 (0.1) | 4.2 (0.4) | 5.3 (1.6) | 12.9 (6.4) | 42.9 (25.5) |
| 2048 | 4.0 (0.4) | 5.5 (1.6) | 12.4 (6.4) | 27.7 (25.5) | 100.4 (101.9) |
| 4096 | 5.2 (0.8) | 7.4 (3.2) | 20.2 (12.7) | 54.2 (50.9) | 198.4 (203.7) |
| 8192 | 7.7 (1.6) | 10.7 (6.4) | 32.1 (25.5) | 104.9 (101.9) | 389.5 (407.4) |

A mat-vec over a few kilobytes costs 3 to 4 µs, one and a half trivial
dispatches, and from about 25 µs of bytes on it runs at the roof. In between
it is 3 to 7 µs above its bytes. The exception is K = 512 with many rows
(42.9 against 25.5), a shape the model does not have.

Two earlier readings of these tools were wrong, and both are corrected here:
- A first version of this paragraph reported a floor of 7 to 11 µs for every
  small mat-vec. The sweep chained 40 links, which finish in under half a
  millisecond. The GPU never reached its sustained clock and the best of 20
  runs was bimodal. `time_graph` now samples for at least 100 ms and the sweep
  chains 400 links; runs agree within 0.3 µs.
- The `mv` table had blamed the few-row shapes (hyper-connection down, router,
  `ssm_out`: section 5, item 1). Where a mat-vec has fewer rows than values
  per row, its chain pads the output back to K, and that padding is a dispatch
  of its own. The table now subtracts it.

### GPU times in place, the convolution step and the head's top-k (GGML patches 0007–0008, 2026-12-05)

**Method.** Metal stamps every command buffer with the times the GPU started
and finished it. `tools/metal_cb_timing.diff` is a measurement aid for GGML's
`ggml-metal-context.m` (not a patch of the build: apply, measure, revert) that
prints both stamps and sets how many nodes go in a command buffer.
`tools/cb_times.py` reads them two ways:

- *256 nodes per buffer, the stock value.* The sum over a step is the GPU's
  busy time per token and the gap to the next step is its idle time. Busy
  time does not see the host's scheduling, which is most of the noise in
  tok/s on a loaded machine. It still moves with the other jobs' memory
  traffic (14.4 to 17 ms within minutes), so arms are interleaved all the same.
- *One node, or one fused group, per buffer.* The time of each kernel in
  place, on the model's weights and a real step's data. These sum to 17.4 ms
  against 14.4 ms busy: independent kernels no longer overlap, and each
  buffer adds 1 to 3 µs. Read them as relative costs.

Before patch 0007 a decode step was 15.0 ms busy and 0.4 to 0.9 ms idle. The
kernel times showed two things the dispatch counts did not:

- **The delta-net convolution was three slow small kernels**: CONCAT 7.0 µs,
  CPY 11.3 µs, and SSM_CONV + silu inside a 33.6 µs buffer with the delta-net
  step. The stock SSM_CONV gives one threadgroup of one thread to each of the
  8192 channels, and the CPY one threadgroup of 3 threads to each. Thousands
  of one-thread threadgroups cost far more than the work in them.
- **TOP_K over the 248320 logits took 346 µs**, a quarter of the head
  mat-vec that reads 540 MB. The stock radix select is one threadgroup of
  1024 threads, so its six passes over the row run on one of the GPU's 38
  cores.

**Patch 0007** is candidate 3 of the list above, without the `qkv` mat-vec.
One kernel, one thread per channel in threadgroups of 256, builds the row
from the cached columns and the new value, takes the stock kernel's dot
product and silu, and writes the shifted columns back to the cache. The
CONCAT output is never written. It serves the 30 delta-net layers (4 taps,
the stock float4 kernel's arithmetic) and the n-gram embedding's dilated
convolution (10 taps, the stock scalar kernel's loop). In place, CONCAT + CPY
+ [SSM_CONV + silu + delta-net step] went from 51.9 to 20.6 µs per layer, and
the n-gram convolution from 47.6 to about 5 µs. Per
decode token that is 62 dispatches and 31 stages fewer (1205 → 1143, 742 →
711); patch 0008 then adds 5 of each inside the TOP_K node.

**Patch 0008** keeps the stock algorithm and its output order, and gives it
all the cores. The stock kernel hands each of the 32 warps of its threadgroup
one chunk of the row. Here each chunk is a threadgroup of 1024 threads and
each pass is a dispatch: four radix-8 histograms, a count, the write. A pass
starts by summing the 32 chunk histograms of the pass before it (in a scratch
buffer after the tensor) and scanning them for the bucket of the k-th value,
which every threadgroup does for itself. The write reproduces the stock
order: indices above the threshold in lane-major order within a chunk, chunks
in order, then the ties, in column order when they do not all fit. Integer
work only. In place: **346 → 60 µs**. With k = 1 two dispatches would do (an
argmax per chunk, then over the chunks), about 45 µs less; not done, since the
chat samples with k up to 64.

**Checks.** `dispatch_bench check` has a "conv step" case for 4, 10 and 7
taps and a "top-k" case (rows of 248320 and 100003 values: random, quantized
so that many values tie with the k-th, constant, zeros of both signs around a
few large values; k = 1, 8, 40, 64). Its output is equal under every switch of
patches 0001–0008, one at a time and all together. `--batch 1` logits on the
five validation prompts, the batch and 300 greedy tokens equal the build
before patch 0003 bit for bit; 200 sampled tokens with a fixed seed are equal
with `GGML_METAL_TOPK_MT=0` and unset; `tools/compare.sh` PASS; `make test`
passes; "fuse 4 ops" appears 31 times per decode step in the listing.

**Speed**, decode tg128 after pp64, one build, 10 blocks of A0 A6 A7 A8 A8 A7
A6 A0 on a quiet machine. A0 sets the six switches of patches 0003–0008 to 0,
A6 only `GGML_METAL_CONV_STEP=0 GGML_METAL_TOPK_MT=0`, A7 only
`GGML_METAL_TOPK_MT=0`, A8 nothing:

| Arm | tok/s | Against the arm before |
|---|---|---|
| A0: patches 0001, 0002 | 57.51 | |
| A6: + 0003–0006 | 63.34 | +10.15% ± 0.22% (10 of 10 blocks positive) |
| A7: + 0007, the convolution step | 67.15 | **+6.01% ± 0.27%** (median +5.83%, 10 of 10) |
| A8: + 0008, top-k over 32 threadgroups | 68.84 | **+2.50% ± 0.34%** (median +2.47%, 10 of 10) |
| A8 against A0 | | **+19.69% ± 0.50%** (median +19.61%, 10 of 10) |

GPU busy time agrees: with patch 0007 off a step is 0.9 ms longer (six
interleaved pairs, 0.75 to 1.9 ms), and with patch 0008 off the head's
command buffer is 0.23 to 0.29 ms longer and no other buffer changes.

A note on the harness: the first 2 × 2 of these two switches showed patch
0008 costing 0.5 ms when 0007 was off. The arm "both off" was passed as one
unquoted variable, and zsh does not split those, so it set one variable to a
string and left the other switch on. Arms with more than one variable now go
through `sh` scripts.

**Where a decode step goes now** (one kernel per command buffer, µs per
token, all patches on):

| Kernels | µs per token | Count | Each |
|---|---|---|---|
| `attn_qkv_gate` | 2318 | 30 | 77.3 |
| output head | 1432 | 1 | 1432 |
| routed experts: down, gate, up | 1393 + 1067 + 1003 | 120 | 34.8, 26.7, 25.1 |
| hc up + gated sum; hc down/inject | 1090 + 980 | 160 | 13.6, 12.2 |
| `ssm_out` | 1061 | 30 | 35.4 |
| shared expert: gate, up, down, gate row | 1318 | 160 | 8.2 |
| `attn_q`, `attn_output`, `attn_k`, `attn_v`, indexer | 530 + 315 + 242 | 50 | |
| router | 432 | 40 | 10.8 |
| `ssm_beta_alpha`, n-gram key and value | 189 + 122 | 32 | |
| **All mat-vecs** | **13518** | 625 | |
| convolution + delta-net step | 617 | 30 | 20.6 |
| router top-k and weights | 418 | 40 | 10.5 |
| MoE tail; attention-side combine + norm | 341 + 279 | 79 | 8.8, 7.0 |
| GLU | 336 | 80 | 4.2 |
| attention layers: flash attention, SET_ROWS, ROPE, CONT, norms | 252 + 208 + 171 + 151 + 148 | | |
| sigmoid and other unary kernels | 219 | 55 | 4.0 |
| TOP_K | 64 | 1 | |
| **All other kernels** | **3494** | 472 | |

Mat-vecs are 78% of the kernel time, and the large ones run at the read roof
(`attn_qkv_gate` reads 26.7 MB in 77 µs, the head 540 MB in 1432 µs: 347 and
377 GB/s).

**Graph order of the attention layers** (`src/qwen4.c`, `build_attention`; no
GGML change). The stage listing of an attention layer had 13 stages. Its
longest path has 7: mat-vec, norm, rotation, the K cache write, attention, the
gate's MUL, the output mat-vec. The other 6 were two chains that the layer
does not wait for but that stood in its way:

- the indexer's pooled key (GET_ROWS, CONT, three ADDs, SCALE, norm,
  rotation, cache write). Dense attention does not read it; it only has to
  be in the cache when the context passes 2051 tokens. It entered the graph
  first, so attention started after its seventh kernel;
- the gate (CONT, sigmoid), which needs only the q mat-vec but entered the
  graph after attention.

The backend puts a node in the current stage when it conflicts with nothing in
it, and its reorder did not interleave the two chains with the attention. So
the nodes now enter the graph stage by stage, one kernel of the keys beside
one of the attention:

    q+gate | k | v | raw key                 4 mat-vecs
    raw-key rows | q norm | k norm | V rows | gate CONT
    GET_ROWS | q rotation | k rotation | sigmoid(gate)
    CONT | K rows
    attention | ADD ×3
    gate MUL | SCALE
    output mat-vec | key norm
    combine + norm | key rotation            the combine is the next block's
    down mat-vec | pooled-key rows

The last two key kernels are added by `q4_graph_build` beside the combine and
the mixer's down mat-vec. Stages per decode token: 711 → 651, the same
dispatches and the same fusions. Checks: the five prompts one token at a
time, the batch, 300 greedy tokens, `--force-qsa`, and a 2627-token text
(one token at a time, in batches, and 80 greedy tokens after it), which
crosses into the QSA regime and so reads pooled keys written in the new
order: all equal the previous build bit for bit. `tools/compare.sh` PASS.
Speed, old binary against new, 10 ABBA blocks: **+1.17% ± 0.16%** (median
+1.17%, 9 of 10 blocks positive; 68.48 → 69.28 tok/s). A first run of 10
blocks read +0.62% ± 1.27% (median +1.70%, 9 of 10): one block was hit by
another process (58 to 60 tok/s for the new binary where every other block
has 64 to 72), and the run was repeated whole rather than trimmed.

**What is left.** The stages are now the longest path of each block for the
kernels there are: 15 per delta-net layer (2 mixer, 4 delta-net, 3 mixer, 6
MoE), 18 per attention layer, about 12 in the head. Fewer stages need new
kernels, each exact in the manner of patches 0003–0007:

1. the convolution inside the delta-net step (30 stages);
2. the routed experts' gate and up mat-vecs with the GLU as their epilogue,
   which is how oMLX does it (40 stages; the GLU as the *prologue* of the
   down mat-vec was rejected above);
3. q and k norm with their rotation, and the gate's MUL as the prologue of
   the output mat-vec (20 stages);
4. TOP_K with k = 1 as two dispatches (0.045 ms);
5. the head's chain of 10 small kernels (once per token).

A stage of small kernels costs 3 to 5 µs, so all of these together are worth
about 0.4 ms, 3%. The GPU's idle time between steps was 0.4 to 0.6 ms: the
next subsection removes 0.19 ms of it. Past that the step is its bytes,
9.1 ms at the read roof against about 14 ms of GPU time now: section 5, items
2 and 3.

### The GPU's idle time between steps (GGML patch 0009, 2026-12-05)

Between two decode steps the GPU has nothing to run: the host has to read the
candidates, sample, write the next token's inputs and encode the graph again.
`tools/metal_cb_timing.diff` now also records when the host woke up, entered
the graph compute and committed each command buffer, on the clock of the
GPU's own timestamps, and `tools/cb_times.py ERR timeline` splits the idle
time with them.

**Where it went** (stock GGML: chunks of 256 nodes, each committed when it is
encoded; medians, µs per step):

| From the end of the GPU's work | Stock | Patch 0009 |
|---|---|---|
| to the host running again (`waitUntilCompleted` returns) | 103 | 105 |
| host: readback, sampling, inputs, scheduler | 32 | 31 |
| entry of the graph compute | 51 | 1 |
| encoding the first command buffer (258 nodes; 49 with the patch) | 170 | 57 |
| its commit | 5 | 5 |
| from the commit to the GPU starting | 111 | 108 |
| **idle before the step** | **513** | **330** |
| gaps between the step's command buffers | 13 | 15 |
| command buffers per step | 17 | 19 |

Two of the six lines are the engine's to remove:

- *the entry.* GGML finds the command buffer boundaries of its multi-threaded
  path, one fusion match per node over the first tenth of the graph, also
  when the chunked path, which does not read them, is taken;
- *the first chunk.* The GPU starts when 256 nodes are encoded. The patch
  encodes 32 first and doubles the size from there (32, 64, 128, 256, ..).
  A chunk ends at the end of a fusable group, so the first one has 49 nodes:
  layer 0's mixer, the `attn_qkv_gate` mat-vec and the convolution, more GPU
  time than the host needs for the next 64 nodes.

**Chunk sizes.** A first chunk of 8 nodes growing fourfold was encoded in
23 µs, but the GPU ran out of work before the second chunk arrived: 31 to
53 µs of gaps per step instead of 12 to 15, and no less idle time in all.
The reason shows in the timestamps of the buffers committed while the GPU was
idle: the GPU started them 120 to 130 µs after the commit whether it had been
idle for 10 µs or for 100 (medians 127, 128 and 129 µs for under 25, 25 to 50
and 50 to 100 µs of idle time). So a commit has to arrive that long before
the GPU runs out, and the first chunk has to last that long. 32 nodes, then
doubling, keeps the gaps at the stock level.

**Measured step by step** first, because the machine was loaded by other
programs (a step took 19.8 ms instead of 14.4) and an ABBA of whole runs
resolved nothing there (12 blocks, runs between 36.9 and 58.2 tok/s:
+0.03% ± 1.35%). With `GGML_METAL_CHUNK_ALT=1` the measurement aid turns the
patch off in every other graph, and adjacent decode steps differ in nothing
else. Over 1778 adjacent pairs (6 runs of 256 tokens): the idle time before
a step is **193.0 ± 4.9 µs** shorter (mean of the middle 80% of the
differences; median 167 µs), the gaps 1.8 µs longer, the step from GPU end to
GPU end 238 ± 38 µs shorter (median 260).

**Speed**, `q4 --bench`, A = `GGML_METAL_CB_RAMP=0`, later the same day with
most other programs closed (one CPU-bound job of the user's still ran; decode
read 64 tok/s instead of 70):

| Run | tok/s, A → B | B against A |
|---|---|---|
| 10 blocks, some runs hit by other jobs (53 to 57 tok/s) | 62.45 → 64.67 | +3.60% ± 1.36% (median +2.35%, 8 of 10 positive) |
| 10 blocks right after, no run disturbed (62.6 to 66.2 tok/s) | 64.04 → 64.67 | **+0.98% ± 0.34%** (median +0.90%, 9 of 10) |
| the 20 together | 63.25 → 64.67 | +2.29% ± 0.75% (median +1.14%, 17 of 20) |

The undisturbed run is the one to keep: 193 µs of its 15.6 ms step are 1.2%.
The first was repeated whole rather than trimmed. Logits and greedy tokens
equal the previous build bit for bit with the switch on and off (the five
prompts, the batch, `--force-qsa`, the 2627-token text); `tools/compare.sh`
PASS.

**Tried and dropped** (same build, runs of 256 decode steps):

- *Spinning on the command buffer's status* instead of sleeping in
  `waitUntilCompleted`: the host ran again 119 µs after the GPU's end instead
  of 113 to 120. The status changes when the notification arrives; the wait
  is not the thread's wake-up.
- *A one-kernel command buffer committed as soon as the host wakes*, so that
  the GPU is already running when the step arrives: the step's first buffer
  started no sooner (180 µs after its commit, 124 to 210 in the runs around
  it) and the host took 30 to 120 µs longer.
- *Running the indexer keys after the head*, so that the GPU works during
  the host's round trip (dense regime: nothing in the step reads them). Not
  built: since the attention layers were reordered they run beside
  attention kernels and cost almost nothing where they are, so moving them
  only trades idle time for work that was free.

**What is left** of the idle time is in section 5, item 8: 210 µs of the
330 are the two latencies around the host's 30 µs, and sampling on the host
needs that round trip.

## 7. All the patches together, measured again (2026-12-05, evening)

The README's tables predated patches 0002 to 0009. They were measured again
in one session, on the build with every patch on, against the same llama.cpp
and oMLX.

**Method.** The engines alternate in ABBA blocks as before. Another session
of the user's was compiling and running tests at times, so a sampler logged
the other programs' CPU use every 2 s (`top`, per process, without the
benchmark's own processes, `kernel_task`, which carries the GPU driver's
work, and Metal's compiler service, which compiles the benchmark's kernels at
its start). A run started only after two quiet samples in a row: no other
program above 60% of a core and less than 190% in all (the desktop alone was
at 70 to 130%). A run is *disturbed* when two or more of the samples taken
during it were not quiet, and a block when one of its runs is.

**Level.** Both engines read about 5% less than in the morning sessions of
the same day: q4 65.3 tok/s against 68.8 after patch 0008 and about 70 with
the attention order and patch 0009, llama.cpp 48.5 against 50.0 to 51.8.
The llama.cpp binary is the same, so this is the machine, not the build. No
thermal warning was recorded (`pmset -g therm`) and the power mode was High
Power. The window server used 45 to 50% of a core throughout, the screen
being in use; whether its share of the GPU is the 5% was not tested. The
ratios below are the results.

**q4 against llama.cpp**, `q4 --bench --bench-pp 512 --bench-tg 128
--bench-reps 3` and `llama-bench -fa 1 -p 512 -n 128 -r 3`, 8 blocks of q4,
llama, llama, q4 (means of the two runs of each engine; tok/s):

| Block | q4 prefill | q4 decode | llama prefill | llama decode | prefill | decode | Disturbed by |
|---|---|---|---|---|---|---|---|
| 1 | 921.3 | 65.40 | 900.2 | 48.36 | +2.4% | +35.3% | |
| 2 | 917.0 | 65.16 | 905.0 | 48.42 | +1.3% | +34.6% | |
| 3 | 822.8 | 63.96 | 815.3 | 48.21 | +0.9% | +32.7% | a compiler |
| 4 | 914.7 | 65.96 | 911.4 | 50.28 | +0.4% | +31.2% | a compiler |
| 5 | 933.5 | 66.52 | 908.3 | 48.75 | +2.8% | +36.4% | a compiler, a test |
| 6 | 915.9 | 65.41 | 900.5 | 48.20 | +1.7% | +35.7% | |
| 7 | 915.4 | 65.55 | 899.2 | 47.92 | +1.8% | +36.8% | |
| 8 | 911.8 | 64.63 | 832.6 | 48.15 | +9.5% | +34.2% | |

Decode: **+34.6% ± 0.7%** over the 8 blocks (median +34.9%), +35.3% ± 0.5%
over the 5 undisturbed. Prefill: median +1.8%; in block 8 one llama-bench
run read 811 tok/s with nothing in the sampler's log. The table before the
patches read +9.4% to +13.5% in decode, and the patches measured one at a
time multiply to +24% (1.0075 × 1.0069 × 1.197 × 1.0117 × 1.0098), which
gives +36% to +41%: the whole is just under the sum of its parts.

**At matched depth**, `--bench-pp D --bench-tg 128 --bench-reps 1` against
`llama-bench -p D -n 0` and `-p 0 -n 128 -d D`, 3 blocks per depth
(*preliminary*; means over the blocks, tok/s):

| Depth D | 512 | 2048 | 4096 | 8192 | 16384 |
|---|---|---|---|---|---|
| q4 decode | 65.20 | 58.63 | 58.52 | 57.41 | 54.16 |
| llama.cpp decode | 48.76 | 47.52 | 47.48 | 46.28 | 45.88 |
| q4 / llama.cpp, decode | +33.7% ± 0.2% | +23.4% ± 0.1% | +23.3% ± 0.3% | +24.2% ± 3.0% | +18.0% ± 0.4% |
| q4 prefill | 916.1 | 859.2 | 815.1 | 779.9 | 758.7 |
| llama.cpp prefill | 904.1 | 843.4 | 801.2 | 786.3 | 776.0 |
| q4 / llama.cpp, prefill | +1.3% ± 0.2% | +1.9% ± 0.2% | +1.7% ± 0.8% | -0.8% ± 1.0% | -2.2% ± 1.7% |
| Disturbed blocks | 0 | 1 | 1 | 3 | 2 |

At 8192 a compiler ran in every block (median +21.6%; one llama-bench run
read 41.4 tok/s). At 16384 q4's prefill read 710 to 776 tok/s over six runs
and llama.cpp's 772 to 785: the -2.2% is q4's first block (710 and 747
tok/s); the other two read -0.5% and -0.6%.

q4's decode drops by a tenth between 512 and 2048 tokens (65.2 → 58.6) and
llama.cpp's by 3% (48.8 → 47.5). Up to 2051 tokens q4 attends densely
(section 2); past that both engines run the QSA indexer, and +23% is the
lead of the kernels alone.

**q4 against oMLX**, `q4 --bench --bench-pp L --bench-tg 128 --bench-reps 2`
and oMLX's own benchmark (prompt length L, 129 generated tokens so that
nothing is uploaded; the server started with its proxies on a closed port),
blocks of q4, oMLX twice with MTP off and on in alternating order, q4.
8 blocks at 1024 tokens, 2 at 4096 and at 16384 (*preliminary*):

| | q4 | oMLX, MTP off | oMLX, MTP on |
|---|---|---|---|
| prefill 1024 | **899–921** (909) | 797–817 (806) | 784–812 (795) |
| decode after 1024 | 64.5–66.8 (65.5) | 71.2–74.4 (72.9) | **75.6–88.8** (83.9) |
| prefill 4096 | 814–815 | **822** | 791–793 |
| decode after 4096 | 57.9–58.5 | 69.7–70.3 | 67–76, one run 54 with a test running |
| prefill 16384 | 715–787, one run 599 | 770–794 | 739–762 |
| decode after 16384 | 54.1–56.4, one run 45 | 67.5–69.4 | 74–92 |

At 1024: oMLX without MTP decodes **11.2% ± 0.4%** faster (per block 9.6% to
13.0%; 12.0% over the 5 undisturbed blocks), down from 13.8% in the morning
and 36% before patches 0003 to 0008; with MTP 28% ± 2%. q4 prefills
12.8% ± 0.2% faster. At 4096 oMLX decodes 20% faster and prefill is within
1%. At 16384 every q4 run had a compiler beside it, and its last one several
programs: about 54 against 68.5 tok/s, 26%. MTP at 16384 is inflated, as
before, because oMLX's benchmark repeats its corpus to fill the prompt.

oMLX loses 6% of its decode speed from 1024 to 16384 tokens (72.9 → 68.5)
and q4 17% (65.5 → 54), most of it at the QSA switch. Against oMLX the next
thing to measure is therefore q4's decode step on the QSA path (the indexer
of one token past 2051 tokens of context), not the short-context step that
patches 0003 to 0009 worked on.

**The agent's resume** (`docs/AGENT.md`, section 7) on a quiet machine: a
saved conversation of 10929 tokens was read again in 17 s, three times: 640
tokens of conversation per second, 740 counting the new system prompt (1639
tokens) that precedes them. The prefill speed of the last batch read 665 to
719 tok/s.

## 8. Past 2051 tokens: the QSA step (GGML patch 0010, 2026-12-05)

Section 7 ended on q4's decode falling by a tenth at the QSA switch while
oMLX's fell by 4%. This section is that step, measured in place and fused.

**What the switch cost.** Up to 2051 tokens the 10 attention layers attend
densely. Past that, each scores the pools of 4 tokens with its indexer, keeps
the best 512 and attends to their cells and to the unfinished pool's (at most
2051 cells). At equal context (1024 tokens, `--force-qsa`, 3 ABBA blocks) the
dense step decoded 8.7% ± 0.7% faster than the sparse one: 14.86 against
16.35 ms of GPU time per token, 1.5 ms for 10 layers. `tools/cb_times.py ERR kernels`,
µs per layer in place:

| Kernel | dense, 1024 | QSA, 1024, before | QSA, 4096, patch 0010 |
|---|---|---|---|
| `LIGHTNING_INDEXER` (the pool scores) | | 10.9 | 11.6 |
| `CPY`: the pool-key cache, F16 to F32, for the indexer | | 12.1 | gone |
| `TOP_K` (512 of the pools) | | 12.5 | |
| `TOP_K_MASK` (fill, scatter) | | 12.5 | |
| `FLASH_ATTN_EXT` (sparse: the scan of the mask row, then the attention) | 36.6 | 101.5 | |
| `TOP_K` + `TOP_K_MASK` + `FLASH_ATTN_EXT`, fused | | | 115.1 |
| the indexer's query projection (`indexer.q_proj`) | | 10.9 | 10.7 |

The selection ran as five dispatches in a chain (q4's cast, the radix
select, the fill and the scatter of the mask, the scan of the mask row inside
the attention node), each about 12 µs where its work is a few microseconds,
and every one of them a barrier for the kernels beside it.

**The fused selection** (patch 0010, `kernel_qsa_select`). One threadgroup of
1024 threads per query row writes the list of cells the attention reads,
straight from the pool scores: the threshold key of the 512th score with the
stock radix passes; the picks above it and the tied ones the stock kernel
would keep; a bitmap of their cells and the tail's in threadgroup memory
(atomic OR); and the list, each thread writing the set bits of its run of
bitmap words at the rank the population counts of the words before it give
(Hacker's Delight 5-1 for the count, 2-1 for walking the set bits). The picks
and the mask are never written: the attention kernel takes the mask value of
a listed cell from `TOP_K_MASK`'s `keep` input, which is what the mask holds
there.

**The graph** (`src/qwen4.c`). The indexer takes the pool keys as F16, as
llama.cpp's graph gives them to it: the cast was q4's own. The sparse layer's
nodes are emitted with the five mat-vecs first and `TOP_K`, `TOP_K_MASK`,
`FLASH_ATTN_EXT` consecutive, which the fusion needs.

**In place** the selection kernel takes 27 µs per layer at 4096 tokens: 11
for the radix threshold, 16 for the picks, the bitmap and the list (2.3 ns
per atomic OR and 11 µs that do not depend on the picks: barriers and the
list's write). Threads per threadgroup against the kernel's time: 32 threads
104 µs, 64: 61, 128: 41, 256: 30, 512: 26, 1024: 27.

**What the timings say about the GPU** (Metalworking, ch. 3: the roof is
measured, not assumed). The attention kernel is not bound by its bytes (a few
megabytes of keys and values). Its time followed two rules across every
variant tried here:

- below about 512 simdgroups in flight, a kernel's time is the length of one
  simdgroup's instruction stream, at about 25 ns per instruction of the
  inner loop, whatever the number of simdgroups;
- above that, it is the total work divided by that capacity.

Dense attention at 1024 tokens is 512 simdgroups with one block of 32 cells
each: 30 µs. Sparse attention over 2051 cells is 512 threadgroups of 2
simdgroups, 1024 simdgroups: 82 µs. The split of the cells over threadgroups,
simdgroups and blocks is the order of the sums, so it is the result's bits
and cannot move.

**Exact.** Logits equal the previous build bit for bit on 2628 and 9713
tokens (one token at a time and in batches of 512), on the five prompts with
`--force-qsa`, with the switch unset and with `GGML_METAL_QSA_SELECT=0`; 120
greedy tokens after 2628 tokens are the same; `tools/dispatch_bench check`
has a case for the fusion (1, 3 and 40 rows; scores with ties, `-inf` and
constants; masked pools, cells past the cache) that is equal with the switch
on and off; `tools/compare.sh` passes, the QSA case included.

**Speed.** `q4 --bench --bench-pp 4096 --bench-tg 128`, A = the build
before (GGML at patch 0009 and the previous graph code, then in
`src/graph.c`), 8 ABBA blocks, a run started only on a quiet machine:

| After 4096 tokens | before | patch 0010 | |
|---|---|---|---|
| decode, tok/s | 58.03 | 60.43 | **+4.1% ± 0.1%** (per block +3.8% to +4.7%, 8 of 8 positive) |
| prefill, tok/s | 759.6 | 812.2 | +6.9% ± 0.7% (per block +2.1% to +8.0%, median +7.7%) |

One block had a compiler of the user's beside it; the 7 others read
+4.2% ± 0.1%. Prefill gains more than decode because a batch of 512 rows paid
the four dispatches over 512 mask rows of up to 16384 cells each. In time
per token the step went from 17.23 to 16.55 ms.

**Rejected: one threadgroup for the heads of a KV head.** The model has 16
query heads over 2 KV heads, and the stock attention kernel reads the keys
and values of a KV head once per query head. A variant (function constant for
the number of heads; the query slots of the kernel's `Q` loop hold the heads
of one KV head) reads them once per group of 2, 4 or 8 heads. Logits were bit
for bit the stock kernel's, and it was slower every time:

| µs per layer | stock | 2 heads | 4 heads | 8 heads |
|---|---|---|---|---|
| dense, 1024 tokens | 37.6 | 131.8 | 224.4 | 407.7 |
| QSA, 4096 tokens | 115.2 | 147.9 | 203.7 | 314.3 |
| the same with scalar scores instead of the `Q × C` score array: dense | 37.6 | 90.3 | 176.9 | 373.5 |
| QSA | 115.2 | 105.3 | 151.4 | 248.2 |

A simdgroup that serves h heads runs h times the instructions, and the time
is the stream's length (the first rule above), not the bytes it saves. Only
the 2-head scalar variant on the QSA path read lower (105.3 against 115.2),
within what two runs on a loaded machine resolve, at the price of a slower
dense path. Not kept.

**A caveat on the profile.** `GGML_METAL_CHUNK_NODES=1` (the node list of
`tools/metal_cb_timing.diff`) prints 4444 lines per decode step and costs
6.6 ms of host time per step: use it with one node per command buffer, where
only the kernels' own times are read, never for the busy and idle times of a
step.

## 9. The three levers against oMLX, again (2026-12-05 and 06)

Section 6 named three things oMLX has and q4 does not: it reads fewer bytes
per token (2.92 GB against 3.24), it launches fewer small kernels, and it
samples on the GPU, so the GPU does not wait for the host between tokens.
This section takes each as far as exactness allows, and says where it does
not.

### Fewer bytes per token: an optional requantized file

**Nothing exact is left here.** A decode step runs at the bandwidth roof on
its large tensors (section 1), so its time is its bytes. The Q8_0 tensors
hardly compress: their bytes carry 7.5 to 7.65 bits of order-0 entropy
(`output.weight` 7.64, `attn_qkv_gate` 7.55, `attn_q` 7.58, `ssm_out` 7.51
and 7.64 on two layers), so an entropy coder would save 6% of them at best,
with a decoder that is serial where the mat-vec is not. An exact two-pass
head (a low-precision copy to find the candidates, the full rows only for
those) was considered and not built: the copy's error has to be bounded row
by row (Cauchy-Schwarz, GVL 2.7), that bound is loose by the order of
√2048 against the typical error, and a sampled token needs every logit the
sampler looks at, not only the largest. What is left is to store the same
weights in fewer bits, which changes the model's arithmetic. It is therefore
not done to the user's file and not on by default: `tools/requant.c` writes
a copy.

**The tool.** `build/requant IN OUT TYPE SUBSTRING...` copies a GGUF (all
its shards) with the tensors whose names contain a SUBSTRING dequantized and
quantized again as TYPE by GGML's own quantizer; everything else, and the
metadata, is copied as it is, plus a key `q4.requant` that records what was
done. A tensor is never moved to a larger type, and a shard without a
changed tensor is cloned (no bytes written on APFS). For this model:

```sh
build/requant IN-00001-of-00002.gguf OUT-00001-of-00002.gguf q6_K \
    ^output.weight attn_qkv_gate ssm_out attn_q.weight attn_output.weight
```

That is every large Q8_0 tensor a decode step reads whole: the head, and the
projections of the 30 delta-net layers (`attn_qkv_gate`, `ssm_out`) and of
the 10 attention layers (`attn_q`, `attn_output`). 81 tensors, 1877.3 →
1449.4 MB per token: the step reads 2.81 GB instead of 3.24 (oMLX's
checkpoint: 2.92). It takes half a minute and 23.2 GB of disk for the first
shard (the second, the n-gram table, is a clone). `^output.weight` is
anchored at the start of the name because `attn_output.weight` contains it.
A clone shares its blocks on disk but not in the page cache: with both files
in use the 11.6 GB table is cached twice. Replacing the cloned shard by a
symbolic link to the original keeps one copy (the benchmarks below ran that
way: with two copies of the table and oMLX's checkpoint loaded, 96 GB ran
out and the warmer of the table stopped).

**The small Q8_0 matrices stay as they are.** The hyper-connection mixers
(359 MB per token), the shared expert (134 MB) and the router (84 MB, F32)
are the next bytes in the list, but their mat-vecs are bound by latency, not
by bytes, and a K-quant decodes more per weight. `dispatch_bench sweep`,
chained µs per mat-vec, Q8_0 against Q6_K on the shapes around theirs:

| values per row × rows | Q8_0 | Q6_K |
|---|---|---|
| 8192 × 256 (hc down/inject is 8192 × 260) | 11.4 | 17.8 |
| 256 × 4096, 256 × 16384 (hc up is 256 × 8192) | 7.4, 17.6 | 7.9, 23.2 |
| 2048 × 256, 2048 × 1024 (shared gate and up are 2048 × 512) | 6.4, 13.6 | 6.6, 14.1 |
| 512 × 1024, 512 × 4096 (shared down is 512 × 2048) | 5.2, 14.7 | 4.6, 8.5 |

Only the shared expert's down matrix would gain (45 MB of 2810), and
patches 0001 and 0002 are written for the mixers' Q8_0.

**Which type.** The stock GGML kernels on the three largest shapes, synthetic
weights, one session on a quiet machine (`dispatch_bench mv`; chained µs per
mat-vec, concurrent GB/s in brackets):

| | Q8_0 | Q6_K | Q5_K | Q4_K |
|---|---|---|---|---|
| `attn_qkv_gate` 2048 → 12288 | 74.5 (374) | 61.0 (368) | 59.0 (316) | 44.5 (349) |
| `ssm_out` 4096 → 2048 | 30.8 (362) | 27.4 (327) | | |
| head 2048 → 248320 | 1429 (378) | 1113 (373) | 1086 (321) | |

The stock Q6_K kernel runs at the roof on these shapes, so it needs no
variant of its own, and its time follows its bytes: 0.41 + 0.10 + 0.32 ms
per token for the three. Q5_K stores 16% fewer bytes than Q6_K and its
kernel reads them 14% slower, so it gains almost nothing over Q6_K.

**The engine on the new file** is as exact as on the original:
`tools/compare.sh` passes on it (tokens identical; logits bit-identical to
llama.cpp on the same file one token at a time, in a batch, with an image
and on the QSA path, fusions off; perplexity 5.5840 against llama.cpp's
5.5235 on 4 chunks, each known to ± 0.43). The same Metal fusions fire on
both files (4117 fused groups of 14 kinds over the same 12-token run): the
five tensors are plain mat-vecs, outside every fused kernel.

**What it does to the model.** `q4 --ppl TEXT --ppl-dump FILE` writes each
scored token's negative log-likelihood and the model's top token, and
`tools/ppl_diff.py` compares two such files token by token. The two runs
share the text, so the difference of the perplexities is far better known
than either (a paired comparison: the standard error is that of the mean
difference). 96 chunks of 512 tokens of llama.cpp's documentation, 24480
scored tokens, original perplexity 3.5412 ± 0.054:

| File | MB per token | Perplexity against the original | Same top token | Top token correct |
|---|---|---|---|---|
| original | 3240 | | | 72.90% |
| *the original with Metal fusions off* (rounding only) | 3240 | +0.13% ± 0.15% | 96.70% | 72.82% |
| head as Q6_K | 3117 | +0.04% ± 0.02% | 98.92% | 72.98% |
| `attn_qkv_gate` as Q6_K | 3057 | +0.21% ± 0.21% | 95.39% | 72.87% |
| `ssm_out` as Q6_K | 3179 | +0.27% ± 0.21% | 95.42% | 72.92% |
| the three above as Q6_K | 2873 | +0.53% ± 0.22% | 94.90% | 72.97% |
| **all five as Q6_K** (the command above) | 2812 | **+0.16% ± 0.22%** | 94.80% | 72.97% |
| the three above as Q5_K | 2672 | +0.94% ± 0.26% | 93.84% | 72.94% |

The second row is the scale to read the others by. With the same weights,
the fused and unfused Metal kernels differ in the last bit, the router's
near-ties amplify that (section 4), and 3.3% of the top tokens change. The
Q6_K files change 5%: the requantization moves the model about as much as
its own rounding does. The head alone is almost free (nothing amplifies an
error in the last mat-vec). The Q6_K rows are within 2.4 standard errors of
no change and do not order themselves by bytes: the five-tensor file reads
0.37% ± 0.20% *lower* than the three-tensor one, and +0.03% ± 0.22% against
the original with fusions off. What they resolve is a cost of a few tenths
of a percent of perplexity at most, with the top-token accuracy unchanged.
Q5_K is past that (+0.94% ± 0.26%) for no more speed.

**Rejected: the routed experts' down matrices as Q4_K.** The GGUF holds
them as Q5_K in layers 0 to 31 (Q6_K in 32 to 39), and their mat-vec is the
slowest for its bytes (`down_exps` 512 → 2048,
8 experts: 30.2 µs chained as Q5_K with patch 0001's packed kernel, 5.8 MB).
On top of the five-tensor file, the 32 tensors as Q4_K (5906 → 4832 MB on
disk, 35 MB fewer per token): perplexity +0.60% ± 0.28% against the
original and +0.44% ± 0.26% against the five-tensor file, top token correct
72.75% (72.90% and 72.97%), for 69.0 to 69.3 tok/s against 68.2 to 69.0 in
two alternations (not an ABBA). A resolvable loss for under 1%: not kept.

Requantizing starts from the Q8_0 weights, not from the float original, so
the result is Q6_K's rounding of Q8_0's. Q8_0 has 127 steps a side and Q6_K
31: the first rounding is about a quarter of the second, and independent
roundings add in quadrature, so the error is about 3% above that of a Q6_K
made from the original (GVL 2.7 bounds a mat-vec's error by its matrix's).

**Speed.** `q4 --bench`, one binary, the two files alternating, 8 ABBA
blocks each, a run started only on a quiet machine (2026-12-05 and 06):

| | tok/s, before → after | |
|---|---|---|
| 1024 tokens, original → the three largest as Q6_K: decode | 64.51 → 68.57 | **+6.3% ± 0.2%** |
| prefill | 899.7 → 872.2 | −3.1% ± 0.1% |
| 1024 tokens, three → all five: decode | 68.83 → 69.47 | +0.9% ± 0.1% |
| prefill | 875.5 → 867.6 | −0.9% ± 0.1% |
| 4096 tokens, original → all five: decode | 60.24 → 64.07 | **+6.4% ± 0.3%** (per block +4.2% to +7.3%) |
| prefill | 814.5 → 775.6 | −4.8% ± 1.4% (median −3.5%; one block disturbed) |

Decode follows the bytes: the first step's 367 MB fewer per token are
0.92 ms of a 15.5 ms step. Prefill pays: a batch's mat-mul is bound by arithmetic, not by bytes,
and a K-quant takes more of it per weight than Q8_0.

**Against oMLX**, its own benchmark in the same session (MTP off and on,
generation length 129 so that nothing is uploaded, the server with no route
to the network), 8 blocks per context length. At 1024 tokens each block ran
both q4 files; at 4096 only the requantized one (see the page-cache note
above):

| tok/s | 1024: decode | prefill | 4096: decode | prefill |
|---|---|---|---|---|
| q4, original file | 65.25 | 903.7 | 60.24 (the table above) | 814.5 |
| q4, requantized file | 69.81 | 870.6 | 64.28 | 785.3 |
| oMLX, MTP off | 72.67 | 813.3 | 70.53 | 824.4 |
| oMLX, MTP on | 81.29 | 796.0 | 73.54 (70.7 to 75.7 by block) | 795.2 |
| q4 original against oMLX, MTP off | −10.2% ± 0.3% | | | |
| q4 requantized against oMLX, MTP off | **−3.9% ± 0.4%** | +7.0% ± 0.3% | **−8.9% ± 0.2%** | −4.7% ± 0.2% |
| q4 requantized against oMLX, MTP on | −14.0% ± 1.3% | +9.4% ± 0.2% | −12.5% ± 0.9% | −1.2% ± 0.2% |

So the bytes were worth what section 6 said they were: with fewer bytes per
token than oMLX's checkpoint (2.81 against 2.92 GB), q4 is 3.9% behind it at
1024 tokens instead of 10.2%. It does not pass it. What is left at 1024
tokens is the two sections below (small kernels and the round trip to the
host); past 2051 tokens it is also the sparse attention step, which is at
the GPU's capacity (section 8) and is where the gap grows to 8.9%; and
oMLX's speculation (MTP) is a lever q4 does not have at all.

### Fewer small kernels

Patch 0010 (section 8) is this lever on the QSA path: five dispatches per
attention layer became one. On the dense path the kernels' times in place
(`tools/cb_times.py ERR kernels`, 1024 tokens of context, µs each, with the
time their bytes take at 360 GB/s) show what the remaining stages cost:

| Kernel | per token | µs each | of which bytes |
|---|---|---|---|
| `ffn_down_exps` (8 experts) | 40 | 34.6 | 17 |
| `ffn_gate_exps`, `ffn_up_exps` (8 experts each, concurrent) | 80 | 26.5, 24.9 | 14 |
| hyper-connection up, with its silu and `hc_pre` | 80 | 13.8 | 6 |
| hyper-connection down/inject | 80 | 12.1 | 6 |
| router | 40 | 10.7 | 6 |
| router's softmax, top-8 and weights (fused) | 40 | 10.5 | |
| shared expert: down, gate, up | 120 | 9.8, 8.4, 8.4 | 3 |
| MoE tail (fused) | 39 | 8.6 | |
| `GLU` | 80 | 4.1 | |

Every stage is 3 to 6 µs above its bytes (section 6, the sweep), the expert
mat-vecs more: 8 experts are 8 short matrices, each with its own ramp. The
shapes of these kernels were swept for patch 0001 and are at their best; what
is left is to merge stages, and the upper bounds measured in section 6 by
deleting the nodes stand: +0.2% for the SwiGLU between gate/up and down,
nothing resolvable for the delta-net gates. The candidates not built, with
the stages they would remove per token: the convolution inside the delta-net
step (30), the routed experts' gate and up with the SwiGLU as their
epilogue (40), the attention layers' norm, rotation and gate as the
prologue of their output mat-vec (20), and the chain of ten small kernels
before the head (10). At 2 to 4 µs a stage that is 0.2 to 0.4 ms per token
for four new kernels, each to be checked bit for bit: about 1.5 to 2.5% if a
stage is worth what it takes in place, which it has not been so far (the
fusions adopted in section 6 returned 1.3 to 3.2 µs per stage removed).
oMLX's kernels do a whole block in two or three launches because they were
written for this model; in GGML each such fusion is a patch.

**Rejected: a shorter top-k for the router** (2026-12-06). The fused
`SOFT_MAX + ARGSORT + GET_ROWS + ...` kernel (stock GGML's
`kernel_topk_moe_f32`: one simdgroup, 8 scores a lane) takes 10.6 µs in place
where `GLU` takes 4.2, and its selection loop is 8 picks, each a scan of
the lane's 8 scores and a 5-step xor-shuffle of (value, key, expert) across
the lanes. Two exact replacements were written, both bit for bit the stock
kernel on a new `dispatch_bench check` case (9 shapes from 32 to 1024
experts, 1 to 32 picks, 1 and 3 rows; 16 kinds of scores: ties, constants,
NaN, ±inf, ±0) and on the engine's logits (the five prompts, 1000 and 3000
tokens, batches, `--force-qsa`, 300 greedy tokens):

| Variant | in place | decode at 1024 tokens |
|---|---|---|
| stock | 10.6 µs | |
| every expert counts the experts that beat it: one threadgroup of 1024 threads, 3 barriers | not measured | 63.5 against 65.1 tok/s (two alternations) |
| a pick as two reductions (`simd_max` of the lanes' best, `simd_min` of the lowest expert that has it) | 11.3 µs | −0.6% to −1.4% (three alternations) |
| *stock with one pick instead of eight* (wrong results: only to time it) | 8.1 µs | |

The last row is why neither can win: a pick costs 0.36 µs, the eight of
them 2.9 of the 10.6 µs, 0.75% of a step in place if they cost nothing. The
rest is the launch and the softmax, which cannot change. A threadgroup of 1024
threads costs more to start than the loop it replaces, and on one simdgroup
a `simd_max` costs more than the shuffles it stands for. Neither is in the
tree; the check case stays (`router top-k`), for the stock kernel. A note for
whoever tries again: an output flag on the picks (the `ARGSORT` view) keeps
the nodes from fusing, so the case reads them through a `GET_ROWS`, as the
experts' mat-vecs do in the model.

### The GPU waiting for the host

Patch 0009 left 330 µs of idle GPU between two steps: 105 from the end of
the GPU's work to the host running again, 31 of host work (readback,
sampling, the next inputs), 57 to encode the first command buffer, 5 to
commit it, 108 from the commit to the GPU starting, and the rest in
scheduling. What oMLX avoids is the round trip itself: its sampling is a
node of the graph, so the next step is queued before this one ends. q4
cannot do that exactly, for two reasons:

- *the sampler.* Greedy decoding is an argmax and could run on the GPU.
  Sampling with a temperature takes exponentials and a running sum over the
  candidates; the GPU's `exp` is not the host's, so the same seed would not
  give the same tokens, and the chat samples.
- *the next inputs.* The step after needs the sampled token's embedding and
  its 16 n-gram rows, which are hashed from the last tokens and read from a
  160M-row table that the host gathers from mapped files (section 2). The
  gather would have to become a GPU kernel over a table that only fits in
  memory on machines with enough of it.

The two latencies (105 and 108 µs) were probed for patch 0009. Spinning on
the buffer's status does not shorten the first. A command buffer started 120
to 130 µs after its commit however long the GPU had been idle, which reads
as a fixed delay from commit to start: if so, a filler kernel that keeps the
GPU busy during the round trip would not start the step sooner (not tried).

**Three ways to hand the step over, in a model** (2026-12-06). A program of
its own, outside GGML (Metal only: 3 ms of GPU work per step, 30 µs of host
work, a first command buffer of 32 dispatches, the three ways alternating
step by step, 996 steps each; medians, µs):

| The first command buffer is | commit or signal → GPU start | GPU idle between steps |
|---|---|---|
| encoded, then committed (what q4 does) | 137.6 | 331.9 |
| encoded during the previous step, committed when the inputs are written | 137.3 | 276.2 |
| committed during the previous step behind `encodeWaitForEvent:`, the event signaled when the inputs are written | 116.0 | 243.6 |

Encoding ahead is worth the encoding (56 µs here). Waiting on an event
starts the GPU 21 µs sooner than a commit does, so the delay is not the
commit's, and a buffer committed ahead cannot be taken back: it could only
hold nodes that do not depend on the sampled token, and a step has none.

**The size of the first command buffer**, again, with the timeline of the
build as it is (510 steps a run; medians): the 49 nodes take 43 to 46 µs to
encode, and the same step with 18 nodes in the first buffer (up to the
`attn_qkv_gate` mat-vec, 160 µs of GPU work) or 14 takes 32 to 38: the cost
is the buffer's, not the nodes'. The idle time fell by 12 to 17 µs and the
step did not get shorter (15398 → 15417 and 15387 → 15409 µs, GPU end to GPU
end), because the step has one more command buffer. Patch 0009's 32 stays.

So what the engine could still remove is the encoding of the first buffer,
43 to 57 µs, 0.3 to 0.4% of a step: encode it while the GPU runs the
previous step (the graph is the same object from step to step) and commit
it when the inputs are written. That needs a second code path in the
backend that proves the graph, its buffers and the encoders' host-side
inputs have not changed since; not built.

### Where this leaves q4

| Lever | Done | Left, and why |
|---|---|---|
| bytes per token | an optional copy at 2.81 GB (oMLX 2.92): decode +6.9% at 1024 tokens, +6.4% at 4096, perplexity within the model's own rounding | fewer bits cost resolvable perplexity for no speed; the small matrices are bound by latency; nothing exact |
| small kernels | patch 0010 (+4.1% past 2051 tokens), after 0001 to 0008 | four stage merges, 0.2 to 0.4% each if they return what the earlier ones did; the router's top-k cannot be made shorter |
| the GPU waiting for the host | patch 0009 (513 → 330 µs) | encoding the first buffer ahead, 0.3 to 0.4%; the two latencies around the host (about 210 µs, 1.4% of a step) need the round trip itself to go, which sampling and the n-gram gather on the host rule out |

With all of it q4 decodes 3.9% ± 0.4% behind oMLX at 1024 tokens and
8.9% ± 0.2% behind at 4096 (requantized copy, MTP off), and prefills 7.0%
faster at 1024 and 4.7% slower at 4096. The exact items left add up to
1 to 2%, so they do not close either gap. What would: MTP speculative
decoding (section 5, item 2), which is what puts oMLX at 81 tok/s, and a
tolerance on the order of the sums in sparse attention (the kernel is at the
GPU's capacity with the stock split of the cells, section 8), which rule 3
leaves to the user.

The third row was wrong about what is left: section 10 takes the round trip
out of the GPU's way without moving the sampler or the gather.

## 10. The first layer ahead of time (2026-12-06)

Section 9 left 330 µs of idle GPU between two decode steps and found
nothing to put there: a command buffer committed ahead "could only hold
nodes that do not depend on the sampled token, and a step has none". One
part of a step depends on the token and on nothing else: layer 0 is a
DeltaNet layer (the n-gram layer is layer 1), so it reads the token's
embedding and its own two states, and no input the host gathers. The GPU
knows the token the host is most likely to choose, the candidate with the
highest logit, the moment the step ends. So it runs layer 0 for that token
while the host wakes up, samples and hands over the rest of the step. If the
host chooses another token, layer 0's two states are put back and the step
runs as before. Greedy decoding always takes that token; a sampler usually
does.

**In a model first** (a Metal program of its own: R of 3 ms, then the
host's 75 µs of work, then the next step's prefix P in 32 dispatches;
blocks of 50 steps alternating). With P committed after the host's work,
as q4 did, the GPU idled 257 to 364 µs a step (quartiles). With P committed
right behind R, and the host woken by a shared event that an empty command
buffer between R and P signals, it idled 1 to 4 µs once P lasted 310 µs or
more, and the step was 300 to 320 µs shorter. The event wakes the host 75
to 85 µs after the end of R, no later than `waitUntilCompleted` on R does.
Layer 0 takes 360 µs on the GPU: long enough.

**In the engine** (`src/qwen4.c`, the session and the graph; no change to GGML). A
decode step is three graphs instead of one:

- the step, which now also leaves the id of its best candidate in a tensor
  of the session (`q4_shape.pick`): a copy of the single candidate, or with
  more candidates an `ARGMAX` over their logits and a gather;
- layer 0 for that id (`q4_graph_build_first`, 114 nodes): it copies the
  layer's two states aside, gathers the embedding, runs the layer with the
  same builder calls as the whole graph and leaves the residual in a tensor
  of the session;
- the next step from layer 1 on (`q4_shape.rest`), which starts from that
  residual; or, when the host's token is another one, two copies that put
  the states back (`q4_graph_build_undo`) and the whole graph.

The step and layer 0 are queued one behind the other with GGML's
asynchronous compute, with an event recorded between them
(`ggml_backend_event_record`); the host waits for the event, not for the
queue. The token the layer ran for is read back from the GPU's tensor, not
computed again on the host, so a tie between two candidates cannot make the
two sides disagree. The gather needs the host's values bit for bit, and the
host dequantizes the Q5_K rows with GGML's CPU routine, which Metal's
quantized gather has not been shown to match; so the embeddings are also
kept in F32 on the GPU, each row written by the host's routine (8 threads
at load, 2.03 GB).

**Four things were wrong on the way**, each found by measuring:

1. *No gain at first* (65.1, 64.3, 63.6 tok/s with, 63.9, 64.7, 64.4
   without). The command-buffer timeline showed the host inside GGML's
   synchronize from 112 µs after the step until 200 µs after layer 0 had
   ended: it was waiting for the layer it had just queued. A debugger gave
   the caller: the scheduler keeps a graph's inputs in host memory and
   copies them to the GPU at every compute, after waiting for everything
   queued there (`ggml_backend_sched_copy_input`). The inputs are now made
   in a context of their own and allocated on the graph's backend before
   the graph is; the host writes them in place (shared memory) and the
   scheduler has nothing to copy. With that: 66.2, 66.1, 66.4 against 64.9,
   65.0, 65.1.
2. *The two state copies* (8.9 and 43.3 µs in place) ran alone at the start
   of the layer's graph. They read what the layer overwrites, so they cannot
   go last; they now enter the graph beside the layer's widest mat-vec
   (`attn_qkv_gate`, 80 µs), as one stage with it. The step went from 15.18
   to 15.02 and 15.06 ms (one run before, two after).
3. *The logits were not the same*: off by up to 4.5e-4 on every step, the
   text unchanged. With `GGML_METAL_FUSION_DISABLE=1` they were identical,
   and the fusion counts gave the kernel: in the whole graph the weighted
   sum of layer 0's experts runs as a `MUL` and a chain of seven `ADD`,
   because the n-gram layer's first nodes enter the graph between the sum's
   views and its `ADD`s; alone in its graph the same sum is one run of
   nodes, which the backend fuses into a kernel that contracts products and
   sums (the difference `tools/compare.sh` turns the fusions off for).
   `q4_graph_build_first` now adds the views with their `ADD`s
   (`bctx.sum_apart`), so the run is broken there as well and the kernels
   are those of the whole graph: one more launch, the same bits. The layer
   runs ahead only in models whose layer 1 is the n-gram layer.
4. *The first candidate is not the best one.* Patch 0008's top-k leaves the
   candidates in index order. With 40 candidates the first one was not the
   host's choice in any of the first 22 steps; the candidate with the
   highest logit is, over 500 tokens of a story with 20 candidates, 443
   times at temperature 0.7 and 441 at 1.0 (`q4 -v` prints the counts).

**Exact**, against the previous build and against itself:

- the logits of every decode step with the layer ahead and with
  `--no-ahead` (`q4 --dump-steps FILE`, new): 249 greedy steps, 175 sampled
  (temperature 0.9, 40 candidates: 25 wrong guesses, so the path that puts
  the states back is in it), 120 and 120 with `--force-qsa`, 60 with
  `--force-dense`: bit-identical, and the text;
- the last-token logits of the previous build (patch 0010) on the five
  prompts, 1000 and 3000 tokens one at a time and in batches, `--force-qsa`,
  and 300 greedy tokens: equal with the layer on and off;
- `tools/compare.sh` PASS, with a fifth part that repeats the first check
  on 96 steps, greedy and sampled, dense and `--force-qsa`; `make test`.

**The GPU's time** (`tools/cb_times.py`, which now counts the small graph
as part of the step; 256 decode steps after 1024 tokens, medians):

| | `--no-ahead` | layer 0 ahead |
|---|---|---|
| step period | 15.341 ms | 15.055 ms |
| GPU busy | 14.963 ms | 14.953 ms (0.363 ms in the layer's graph) |
| idle before the step, median | 289 µs | 1 µs |
| idle in a step, mean | 382 µs | 106 µs |

The work is the same; the idle time went. The mean is not the median
because of a tail: 75 of 511 steps still had more than 50 µs of idle time.
In 41 of them the host's first commit came later than 240 µs after the step
(it has to arrive some 125 µs before the layer ends, section 6). In the
others the commit was on time and the GPU started the buffer 0.4 to 1.2 ms
after it, or took that much longer over the layer: the GPU was not q4's
alone. `--no-ahead` has the same tail (commit to GPU start: median 106 µs,
95th percentile 661).

**Speed.** `q4 --bench`, tg128, A = `--no-ahead`, 8 ABBA blocks each, one
session:

| File | context | A, tok/s | layer 0 ahead | decode | prefill |
|---|---|---|---|---|---|
| original | 1024 | 65.72 | 66.65 | **+1.4% ± 0.2%** (per block +0.9% to +1.7%) | −0.5% ± 0.4% |
| original | 4096 | 60.39 | 61.48 | **+1.8% ± 0.2%** (per block +0.8% to +2.9%) | −0.1% ± 0.2% |
| requantized copy | 1024 | 69.47 | 70.92 | **+2.1% ± 0.2%** (+1.4% to +2.6%) | +0.0% ± 0.2% |
| requantized copy | 4096 | 64.45 | 65.92 | **+2.3% ± 0.3%** (+0.8% to +3.2%) | −0.3% ± 0.1% |

The first row is a second run of its eight blocks. In the first run another
program took the GPU during one block (prefill 740 instead of 900 tok/s):
+1.0% ± 0.7% with it, +1.2% to +2.1% in the other seven.

**With a sampler** (temperature 1.0, 20 candidates, 600 tokens, the same
seed with and without, one run each on the timeline): 528 guesses of 600
were right. A step after a right guess took 14.921 ms, against 15.194 with
`--no-ahead`; the step whose guess was wrong took 15.008 and the step after
it, which runs layer 0 again behind the two copies, 15.274. So a wrong guess
costs 0.17 ms where a right one saves 0.27, and the layer pays from 38% of
right guesses up. Over the run the mean step went from 15.236 to 15.032 ms
(−1.3%).

**What it costs.** 2.03 GB of memory for the F32 embeddings, and 0.17 s at
start for a two-token run (1.39 to 1.46 s against 1.22 to 1.30): the table
is written while the prompt is evaluated, and a long prefill right after
load reads 0.3% slower for it. Five small kernels a step (the two state
copies, the gather, the copies of the residual and of the token id), seven
with more than one candidate.

**The switch.** `--no-ahead`, or `Q4_AHEAD=0`. It is also off on the CPU
backend, with `Q4_TRACE` (the trace reads tensors after each node), without
Metal's shared buffers, and when the F32 table cannot be allocated. Only
single-token steps wait on the event: GGML's wait for an event gives up
after 60 s and aborts, and the end of a prompt can take long (the first one
reads the weights from the disk), so there the host waits for the chunk as
before and queues the layer after it.

**Tried for the tail, and dropped.** The host has 240 µs from the end of a
step to its first commit and usually needs 190: 111 to wake up, read the
candidates, sample and write the inputs, 78 to encode and commit the first
buffer. Four other ways to learn that the step is done, in a
second model (R 3 ms, P 360 µs behind it; 570 steps each, alternating;
from the GPU's end of R to the host knowing, µs):

| The host | median | 90th | 95th | 99th percentile |
|---|---|---|---|---|
| waits on the event (what q4 does) | 77.5 | 168 | 349 | 684 |
| the same at user-interactive QoS | 79.4 | 163 | 362 | 639 |
| spins on the event's value | 67.2 | 153 | 285 | 579 |
| spins on a word the last dispatch of R writes | 36.4 | 130 | 276 | 527 |
| waits on an event 1.4 ms before the end, then spins on the word | 69.1 | 120 | 286 | 594 |

The tail is the same whatever the host does, so it is not the thread's
wake-up; the priority does nothing. Spinning on memory the GPU writes saves
41 µs in the median, but it reads a buffer before the command buffer that
writes it is reported complete, which Metal does not promise to be whole,
and the median is not what is left. Nothing here is in the tree.

**Against oMLX** (its own benchmark at tg129, MTP off; q4 on the requantized
copy of section 9 with the layer ahead; 8 blocks of q4, oMLX four times, q4,
at each context; oMLX's two runs without MTP are averaged):

| context | q4, tok/s | oMLX | decode | prefill |
|---|---|---|---|---|
| 1024 | 71.06 | 72.41 | −1.9% ± 0.3% (per block −3.2% to −0.8%; 7 blocks, in the eighth one of oMLX's runs read 43 tok/s) | +9.2% ± 0.7% |
| 4096 | 66.39 | 70.53 | −5.9% ± 0.3% (per block −7.7% to −5.1%) | −4.6% ± 0.3% |

Before the layer ran ahead these were −3.9% ± 0.4% and −8.9% ± 0.2%
(section 9). With MTP on, oMLX read 82.2 and 76.0 tok/s (medians).

## 11. What is left is work: the last exact steps (2026-12-06)

With layer 0 ahead the GPU no longer waits. On the requantized copy of
section 9 (`tools/cb_times.py`, one run each, 96 decode steps):

| context | step period | GPU busy | idle before the step |
|---|---|---|---|
| 1024 | 14.033 ms | 13.937 ms (0.375 in layer 0's graph) | 0.001 ms |
| 4096 | 14.964 ms | 14.889 ms | 0.001 ms |

So a step is as long as its kernels, and what follows is about them. Each
kernel's time in place (`tools/cb_times.py ERR kernels`: one node or fused
group per command buffer, so the times add up to more than a step, 15.77 ms
at 1024; µs per decode step, 1024 tokens):

| kernel | µs | calls × µs |
|---|---|---|
| `attn_qkv_gate` mat-vec | 1847 | 29 × 63.7 |
| routed `ffn_down_exps` | 1349 | 39 × 34.6 |
| `output.weight` | 1108 | 1 |
| mixer up mat-vec with its silu and the stream mix | 1082 | 78 × 13.9 |
| routed `ffn_gate_exps`, `ffn_up_exps` | 1032, 969 | 39 × 26.5, 24.8 |
| `ssm_out` | 886 | 29 × 30.6 |
| convolution step and delta-net step | 597 | 29 × 20.6 |
| mixer down mat-vecs (`hc_ffn_`, `hc_attn_down_inject`) | 538, 477 | 39 × 13.8, 12.2 |
| `attn_q` | 451 | 10 × 45.1 |
| router mat-vec, router top-k | 420, 402 | 39 × 10.8, 10.3 |
| shared expert (down, gate, up, its gate) | 384, 333, 333, 230 | 39 × 9.8, 8.5, 8.5, 5.9 |
| dense attention | 370 | 10 × 37.0 |
| MoE tail | 342 | 39 × 8.8 |
| GLU | 321 | 78 × 4.1 |
| `attn_output` | 279 | 10 × 27.9 |

After 4096 tokens the only rows that change are the attention's: selection
and sparse attention 1148 (10 × 114.8, of which the selection kernel is 27),
the pool scores 116, the indexer's query projection 107, two more rotations.

The mat-vecs over long rows are at the memory's rate (`attn_qkv_gate` 20.6 MB
in 63.7 µs, the head 417 MB in 1108 µs; the stream roof is 366 GB/s). A
DeltaNet layer with its MoE is 14 stages, 271 µs, and about 115 µs of that
is above what its bytes cost at the roof: launches of kernels that are too
short to fill the GPU, and the Q5_K experts over rows of 512 values, which
the GPU decodes at 247 GB/s.

### Adopted

**Pools only when a token completes one** (`src/qwen4.c`, the session and the graph;
no change to GGML). Past 2051 tokens every decode step pooled again the
indexer keys of the pool its token belongs to: seven small kernels after the
key's mat-vec in each attention layer, in the way of the pool scores. A pool
is read only once its four tokens are there (the pool mask), so a token needs
to pool only if it is the fourth. The other three steps in four run a graph
without the chain (`q4_shape.n_new == 0`), in which the scores stand beside
the K cache's rows; the two graphs alternate and are both kept. Exact: the
pooled key that is read is computed from the same four raw keys by the same
kernels, later; the logits of the build with patch 0010 (section 9's) on 3000
tokens one at a time, in batches and with `--force-qsa`, and 300 greedy
tokens, are equal with the switch on and off. Decode after 4096 tokens,
8 ABBA blocks, A = `Q4_POOL_LAZY=0`: +1.01% ± 0.56%; one block had another
program on the GPU, the seven others give +0.48% ± 0.20%. At 1024 tokens the
dense path already ran the chain beside the attention (section 6): no
effect. `Q4_POOL_LAZY=0` turns it off.

**The head's top-k for one candidate** (GGML patch 0011). Greedy decoding
asks for one candidate, and the largest of 248320 logits needs no radix
select: a maximum per chunk and a maximum over the chunks, with the stock
kernel's tie rule, two dispatches instead of patch 0008's six. In place the
node went from 59.7 and 60.6 µs to 9.2 and 9.4. Decode, 8 ABBA blocks at each
context, A = `GGML_METAL_TOPK_ONE=0`: +0.24% ± 0.21% at 1024 tokens (66.17 →
66.32 tok/s), +0.30% ± 0.24% at 4096 (62.01 → 62.19); the 16 blocks together
+0.27% ± 0.16%. The 50 µs are 0.33% of a step: the blocks read that much and
do not resolve it. Only k = 1; a sampler with more candidates runs 0008 as
before.

**Q6_K rows of 512 values, 8 to a simdgroup** (GGML patch 0012). Only the
requantized copy has such rows (the routed down projections of layers 32 to
39). Chained, 8 experts 512 → 2048: 31.5 to 32.0 µs with the stock 2 rows × 2
simdgroups, 28.0 to 28.4 with 8 × 2 (8 × 4: 29.0 to 29.3; 16 rows: 31.0 to
31.9; 32: 32.6 to 33.0; 4 × 8: 34.5; 1 row: 40.8 to 41.9). In place the 39
routed down projections of a step went from 1354.5 and 1355.8 µs to 1340.9
and 1347.7: 10 µs, under 0.1% of a step, no ABBA run. On the large Q6_K
matrices (`attn_qkv_gate`, `ssm_out`, the head) no shape was repeatably
better than the stock one; a 20.5 µs reading for `ssm_out` at 1 × 4 did not
come back in three repeats (27.8, 27.8, 28.2).

**The sparse attention kernel, leaner** (GGML patch 0013). With one query
row the kernel's 1040 simdgroups (16 heads × 65 blocks of 32 cells) are about
what the GPU runs at once, so it lasts as long as one simdgroup's instruction
stream (section 8). Three things in that stream were only bookkeeping:

| in place, µs per attention layer (selection + attention) | stock | with |
|---|---|---|
| the K and V row strides as constants (a row's address was a 64-bit multiplication per cell, per lane, twice) | 114.5, 114.8 | 112.2, 112.5 |
| and the V loop reusing the cell indices the K loop read | 115.0, 115.0, 116.0 | 108.4, 107.6, 108.2 |
| and the indices passed between lanes by a broadcast, not through threadgroup memory | 114.5, 114.3 | 102.5, 102.4 |

The cells, their order, the values loaded and every floating-point operation
are the stock kernel's, so the bits are too: `tools/dispatch_bench check`
gives the same file with the switch on, off, and from the build before, also
with the stock selection (`GGML_METAL_QSA_SELECT=0`), and the engine's logits
equal those of the build with patch 0010. Decode after 4096 tokens, 8 ABBA
blocks, A = `GGML_METAL_FA_LEAN=0`: **+0.78% ± 0.14%** (66.29 → 66.80 tok/s;
per block +0.13% to +1.24%, median +0.89%). In that build the form was also used on
batches, and prefill lost 1.83% ± 0.18% (779.6 → 765.3 tok/s): a batch of rows
fills the GPU, where the time is the total work and not one stream's length,
and a broadcast is not cheaper than a load there. So the host selects the
form only for one query row. Two more of the same kind made the kernel
slower and are not in: the lane's query elements read once per block
instead of once per cell (113.2, 113.5 against 112.2, 112.4), and the
soft-max's probabilities passed by a broadcast (103.5 against 102.5 sparse,
38.0 against 37.1 dense). The dense kernel is unchanged.

### Rejected

**A mat-vec's rows in two mat-vecs, to hide one beside another kernel.**
`attn_qkv_gate` is the widest mat-vec of a DeltaNet layer and a third of its
rows, the z gate, is read only by the delta-net step, after the convolution.
A row's sum does not depend on the rows beside it, so two mat-vecs on two
row ranges of the matrix give the same bits (the logits of 120 decode steps
compared), and the z rows can be sent to the convolution's stage. The backend opens a stage
only for a node that reads what the open one writes, so z was given a copy
of its input made beside the first mat-vec; the stage log
(`GGML_METAL_GRAPH_DEBUG=1`) showed the layout as intended. Slower: 70.0,
70.0, 70.1 tok/s against 70.7, 71.5, 72.0 at 1024 tokens (alternating runs).
Alone, the two parts take 71.0 µs together against 63.7 for the whole, and
the convolution's stage is too short to hide the second one.

The same for the attention's `attn_q`, whose gate rows (half of it,
interleaved head by head, so copied into a matrix of their own at load) are
read only after the attention: the gate's mat-vec beside the selection
kernel, which is one threadgroup and lasts 27 µs. Same bits (120 steps with
`--force-qsa`); the stages as intended; no gain: GPU busy per step 15.120, 14.986, 15.162 ms with, 15.040,
15.246, 15.139 without, and 68.38, 68.09, 67.66 against 68.48, 67.57, 68.23
tok/s at 4096. Two kernels that both have work to do share the GPU: what
overlaps is launch latency, not work, which is also why the in-place times
above add up to only 1.7 ms more than a step. Neither is in the tree.

**Independent chains side by side.** Past 2051 tokens an attention layer
has two chains that do not depend on each other (the query's projection,
norm and rotation; the indexer's projection, norm, rotation, scores and
selection, about 61 µs), and GGML's barriers make every stage wait for the
longest kernel in it. A model in a Metal program of its own (a kernel, then
a main chain of three and a side chain of five, then a join; GPU time per
layer):

| encoding | µs per layer | |
|---|---|---|
| one encoder, stage by stage, barriers between stages (GGML) | 222.1 | |
| the four passes in four command buffers | 257.9, 258.0 | four buffers, or four ranges of one |
| four encoders of one command buffer | 248.1 | |
| one buffer with hazard tracking off | 154.1 | joins read another layer's values |
| every stage a command buffer | 258.8 | the cost of a boundary |
| the side chain on a second queue | 210.8 | joins read another layer's values |
| the two chains on disjoint buffers | 256.5, 255.9 | |

A barrier on one buffer holds back dispatches that do not touch it, and
passes run one after the other whatever they read. The two ways that
overlap the chains lose the order with the join. Nothing to adopt.

**The routed down projection** (30 µs chained, 15.8 at the roof for its
bytes, the widest gap of any mat-vec): 8 and 16 rows per group in the packed
Q5_K kernel of patch 0001 (stock 4 × 2: 30.3 to 30.4 µs; 8 × 2 31.1; 16 × 2
31.5; 8 × 1 31.2; 16 × 1 31.3; 8 × 4 31.7), and a row's quantized bytes read
in three 8-byte loads instead of 24 single ones (same bits; 31.5 against
29.8 to 30.3, and 11.9 to 12.1 against 11.6 to 11.8 on the mixer's Q5_K
rows). The kernel is bound by the arithmetic of decoding Q5_K, not by its
launches or loads.

**Attention.** One threadgroup for the heads of a KV head, measured again by
mistake (section 8 has it): bit-identical and slower at 2, 4 and 8 heads
(decode after 4096 tokens 60.2, 60.5 tok/s stock; 59.9, 59.9; 58.6, 58.0;
54.2, 54.7). The 8 query heads of a KV head as an 8-row matrix with the GPU's
8 × 8 matrix operations, in a program of its own: right to 3e-8 against
doubles, not bit-identical (another order of sums), and slower: 60.9 to 66.0
µs for 1024 cells against 30 to 37 for the stock kernel, 74.2 to 119.9 for
2051; a matrix load and multiply-accumulate costs about nine instruction
slots, not one.

**Fewer bits on the head** (requantized copies of the original file with
only `output.weight` changed, 24480 tokens, `tools/ppl_diff.py`): Q4_K
perplexity +0.605% ± 0.081% against the original (+0.568% ± 0.084% against
the Q6_K head of section 9's copy); Q5_K +0.144% ± 0.042% (+0.108% ± 0.047%).
Both are resolved costs, and they buy nothing: Q5_K is decoded at 319 GB/s,
so the Q5_K head takes 1098 µs chained against 1119 for the Q6_K one, and
decode read 66.8 tok/s with the Q4_K head and 67.5 with the Q5_K one (two
runs each). Not made.

**Set aside by estimate, not built**: the n-gram layer's key ahead of time
(its mat-vec reads the host's n-gram rows; only one norm does not); the two
state copies of layer 0 written to alternate buffers (they already hide
beside `attn_qkv_gate`); pruning the head by bounds on the row norms (the
bounds are far too loose); the raw indexer keys later on the dense path
(0.1%); the head's top-k in two dispatches for any k (0.18%); the mixer's
down and up mat-vecs in one kernel (one stream far too long); the
convolution step inside the delta-net step (two value heads share a q/k
head, so the cache shift would be written twice; 0.4%); the GLU inside the
gate and up mat-vecs (bound +0.2%); more layers ahead (layer 1 needs the
host's n-gram rows); the indexer's chain as one threadgroup (too slow).

### Reading and steering the stages

`GGML_METAL_GRAPH_DEBUG=1` with `q4 -v` prints the nodes in the order the
backend encodes them, and "(concurrent)" on a node that joined the open
stage (`GGML_METAL_GRAPH_OPTIMIZE_DISABLE=1` shows the order before the
backend's own reordering). Three things learned while placing nodes:

- A node joins the open stage unless it reads what that stage writes or
  writes what it reads, so a node with no recent dependency runs as early as
  its position allows. To send it to a later stage, give it a copy of its
  input (`ggml_cont`) made in the stage before: it then conflicts with that
  stage and opens the next one. Both splits above were placed this way.
- With `--force-qsa` on a short prompt the log is not the decode step's. A
  context of a few tokens has at most 128 pools, the pool top-k is then not
  the radix one, and patch 0010's selection is neither packed nor fused; the
  backend's reorder pass then pulls independent nodes (the gate's sigmoid)
  between the top-k and the attention. The sparse path's stages have to be
  read at a real context: `--bench --bench-pp 4096 --bench-tg 6 -v`.
- A fused group prints its first node only. The selection group is the
  exception: its three nodes print one by one and run as one kernel.

### Against oMLX, and where this leaves q4

The same run as at the end of section 10 (oMLX's own benchmark at tg129,
MTP off; q4 on the requantized copy with the layer ahead; 8 blocks of q4,
oMLX four times, q4, at each context; oMLX's two runs without MTP are
averaged), with everything above in the build:

| context | q4, tok/s | oMLX | decode | prefill |
|---|---|---|---|---|
| 1024 | 71.75 | 72.25 | −0.69% ± 0.07% (per block −0.90% to −0.38%) | +7.9% ± 0.4% |
| 4096 | 66.56 | 69.49 | −4.21% ± 0.24% (per block −5.03% to −2.96%) | −5.2% ± 0.4% |

Section 10 had −1.9% ± 0.3% and −5.9% ± 0.3%. With MTP on, oMLX read 82.3
and 72.9 tok/s (medians of 16 runs; 76.5 to 88.7 and 64.3 to 77.5).

Sections 10 and 11 together, against the build with patch 0010 (section
9's), `q4 --bench` tg128 on the requantized copy, 8 ABBA blocks at each
context, after the run against oMLX:

| context | patch 0010, tok/s | now | decode | prefill |
|---|---|---|---|---|
| 1024 | 67.61 | 69.68 | **+3.06% ± 0.19%** (per block +2.18% to +3.70%) | +0.25% ± 0.14% |
| 4096 | 61.62 | 64.95 | **+5.42% ± 0.29%** (per block +3.83% to +6.39%) | +0.77% ± 1.29% |

In the first four blocks at 4096 another program was running (prefill read
637 to 756 tok/s in both builds, 771 to 784 in the other four); the four
clean blocks give decode +4.9% to +6.4% and prefill +0.2% to +0.8%.

q4 has not reached oMLX in decode. At 1024 tokens the difference is 0.10 ms
of a 13.94 ms step; at 4096 it is 0.63 ms of 15.02, and it is the sparse
path: from 1024 to 4096 tokens the step grows by 1.09 ms in q4 (ten times
the selection and the sparse kernel instead of the dense one, 65 µs more per
layer, the pool scores, the indexer's query projection and its rotations)
and by 0.55 ms in oMLX.

| Lever | Done | Left, and why |
|---|---|---|
| bytes per token | the optional copy at 2.81 GB (oMLX 2.92) | the mat-vecs over long rows run at the memory's rate; fewer bits on the head cost resolvable perplexity for no speed |
| small kernels | patches 0001 to 0013, the graph's order, lazy pools | every exact change of this section is under 1%, and the ones measured last gave nothing: the kernels left are bound by arithmetic (Q5_K rows of 512 values, the attention's cells) or already overlap |
| the GPU waiting for the host | the first layer ahead (section 10): 1 µs idle before a step | a tail of steps in which another program has the GPU |

What would close the rest at 4096 tokens is not exact: another order of the
sums in sparse attention (the kernel runs 1040 simdgroups of 32 cells, each
cell a dot product reduced across the lanes; a matrix form or another split
of the cells changes the last bit), which rule 3 leaves to the user. Beyond
that there is MTP speculative decoding (section 5, item 2), lossless in
oMLX and what puts it at 82 tok/s; not built at the time of this section
(it is section 13).

## 12. A GGUF in one file, and ds4 on the same file (2026-12-09)

antirez's ds4 runs Qwen4-35B-A3B from one file,
`Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf` (65.35 GB): the routed experts' gate,
up and down matrices at Q4_K (123 tensors), every other weight in BF16
(22.7 GiB of weights in all), and the n-gram table in BF16 as the last
tensor (38.15 GiB). q4 loaded it and then failed in the first pass ("graph
compute failed", `kIOGPUCommandBufferCallbackErrorOutOfMemory`).

The loader wrapped a shard's whole data section in one zero-copy Metal
buffer, and kept the table out of the GPU only by giving it a shard of its
own, as unsloth's files do. Here the table shares the file with the weights,
so the buffer covered 61 GiB with a largest tensor of 38 GiB. GGML's Metal
backend splits a mapping larger than the device's buffer limit into views
that overlap by the largest tensor: 59,719 + 41,656 + 21,000 + 343 MiB =
122.7 GiB of views on a 96 GB machine.

`q4_shard_bind` now takes the name of a tensor that stays on the host and
binds the two runs of the data section around it, so no GPU buffer covers
the table wherever it lies: on this file one buffer of 23,249 MiB (the size
ds4 maps), bound in 1.9 s. The table is read from the file as before (the
warmer, the parallel row readers); its pages get `MADV_RANDOM`, the weights
`MADV_WILLNEED`. Nothing changes for the split files: the table's shard
binds no buffer, the other shards bind one.

Validation (`tools/compare.sh`, 2026-12-09): PASS on antirez's file (tokens
identical, logits bit-identical one token at a time and in a 322-token
batch, the QSA path bit-identical, perplexity 4.3262 ± 0.117 against
llama.cpp's 4.3291 ± 0.118, the first layer ahead bit-identical) and PASS
again on UD-Q4_K_M (4.2820 ± 0.115 against 4.2941 ± 0.115).

### q4 and ds4 on that file

One run each, not ABBA blocks: two engines on one file, to see where q4
stands, not a claim about a change. Same text (the first tokens of *I
promessi sposi*), greedy, 96 generated tokens, M2 Max, ds4 at `807d81a`
with `ds4-bench`.

| context | ds4 prefill | q4 prefill | ds4 decode | q4 decode |
|---|---|---|---|---|
| 1024 | 468 tok/s | 814.6 | 34.0 tok/s | 44.8 |
| 4096 | 530 | 731.2 | 31.7 | 45.5 |
| 8192 | 547 | 766.6 | 32.0 | 47.7 |

The same engine on UD-Q4_K_M: 732 and 837 tok/s of prefill, 64.3 and 62.8
of decode at 1024 and 4096. The BF16 file costs q4 a quarter of its decode
speed, because a token reads more bytes of weights.

### ds4's optimizations, one by one

| ds4 | q4 |
|---|---|
| single-token MoE reduce folded into the down kernel | the MoE tail (patch 0006) |
| hyper-connection kernels | the mixer step (patch 0004) |
| attention decode simdgroup layout | lean flash attention (patch 0013), the QSA step (patch 0010) |
| n-gram reads while the GPU runs layer 0 | the first layer ahead of time (section 10), the table warmer and the parallel readers |
| BF16 copy of BF16-valued F32 router rows, GPU gather of prompt embeddings | not needed: the router and the embedding are read in their file type |
| Q4_K experts grouped for short prefills | GGML's small-batch kernels; none for K-quants on 2 or 3 rows (see below) |
| Metal 4 tensor API for BF16 tiles | does not apply: ds4 itself turns it off before the M5 |
| MTP speculative decoding (`--mtp`) | missing when this table was made; `--mtp` since section 13 |

What ds4 had and q4 did not was the speculation. Measured in ds4 on this
machine (`--mtp --nothink --temp 0`, 256 tokens, context 2048): a prose
prompt 36.0 → 50.1 tok/s (+39%; 105 of 150 first drafts accepted, 70%), a
code prompt 36.1 → 56.7 tok/s (+57%; 122 of 134, 91%). A cycle (draft and
two-row verification) costs ds4 1.23 times an ordinary step. With it ds4
(50 to 57 tok/s) passes q4 without it (45 to 48) on this file. The greedy
text was the same with and without `--mtp` on the prose prompt and differed
from character 615 on the code prompt: an accepted token keeps the state of
the two-row pass, whose kernels sum in another order than the one-row ones.

What a two-row pass costs q4 today, from the prefill of a 384-token prompt
in batches of 1, 2, 3, 4 and 8 rows (one run each):

| file | 1 row | 2 rows | 3 | 4 | 8 |
|---|---|---|---|---|---|
| antirez's (BF16) | 18.2 ms | 23.4 | 30.4 | 29.5 | 41.2 |
| UD-Q4_K_M | 13.4 ms | 19.9 | 22.7 | 24.3 | 32.0 |

A second row costs 28% on the BF16 file (GGML's `mul_mv_ext` kernels read a
weight once for 2 to 8 rows) and 49% on the K-quant file. Section 13 has
where those go, kernel by kernel: not into the mat-vecs over the shared
weights, which are Q8_0 in that file and have such kernels (the K-quant
ones, from 4 rows only, are the experts'), but into the experts, which each
token reads for itself, and into the small kernels that run fused on one
token and one by one on two.

## 13. Speculative decoding with the MTP block (2026-12-09)

The model file ships a block that predicts the token after the next
(`blk.40`: an attention layer with its own keys and values, a MoE, a head
mixer; llama.cpp's `graph_mtp`). ds4 and oMLX decode with it; q4 did not
(section 5, item 2). It is now in the engine as `--mtp`, off by default.

**How it runs.** When the caller evaluates one token and asks for its
candidates, the session asks the block for a draft of the token that will
follow it (one small graph: the block, then the output matrix), and
evaluates the two as a batch of two. The caller gets the first row's
candidates and samples as always. If the token it evaluates next is the
draft, that pass has already run and the second row's candidates are
returned at once; if not, the draft is taken back. A batch of two reads
every shared weight once, so the second token costs a fraction of a step.
Sampling stays where it was: the session never chooses a token, so this is
exact at any temperature in the sense that every token is drawn from the
model's own logits for the true prefix. Details, all in `src/qwen4.c`:

- The block attends to its own keys and values at every earlier cell, so
  every pass of a session with `--mtp` also writes the block's cache rows
  for its cells, prompts included (`build_mtp_rows`: the projection of each
  token's embedding with the residual of the token before it, the mixer, the
  key, value and indexer-key writes). Those nodes enter the graph after all
  the others, so the trunk is computed by the same kernels in the same
  order as without them.
- A draft that is not chosen must leave no trace. Its rows in the attention
  caches are simply overwritten by the next pass. The recurrent states are
  not: a pass with a draft also leaves each of them as it was before its
  last token (`q4_shape.mid`): the delta-net state from the recurrence's
  second snapshot, the two convolution histories from a view one column
  earlier, the residual the block reads. A small graph copies them back.
- The first layer ahead of time (section 10) is off in such a session: a
  batch of two cannot start after layer 0.
- Snapshots (`--prompt-cache`) of such a session hold more tensors and carry
  version 3; a session without `--mtp` writes and reads version 2, and
  neither loads the other's.

### Exactness (rule 3)

**Without `--mtp` nothing changed.** The full-vocabulary logits of every
decode step (`--dump-steps`) are bit-identical to the build before this
work on five runs, 200 steps: a greedy completion, one sampled at 0.7, a
chat, a 3000-token context, `--no-ahead`. `tools/compare.sh` passes on both
files (the corpus too: QSA path and perplexity); `make test` passes.

**With `--mtp` the logits come from other kernels**, which is the
deliberate arithmetic change of this section. A batch of two is not summed
in the order of a decode step; that starts in the last bits, and the MoE
routers' near-ties (section 4) turn some of it into small changes of the
logits. Measured where it is largest, a whole prompt evaluated in chunks of
1 against chunks of 2 (`--batch`, last token's logits, `compare_logits`):

| file | context | top token | max \|d\| | KL | top 10 |
|---|---|---|---|---|---|
| UD-Q4_K_M | 256 | same | 0.0005 | 2.7e-9 | 10/10 |
| | 1024 | same | 0.31 | 7.2e-4 | 10/10 |
| | 3000 | same | 0.81 | 4.8e-2 | 9/10 |
| antirez's (BF16) | 256 | same | 0.31 | 1.2e-3 | 10/10 |
| | 1024 | same | 0.05 | 2.7e-5 | 10/10 |
| | 3000 | same | 0.09 | 4.6e-5 | 10/10 |

That is every token of the context in a pair. A session with `--mtp`
evaluates the prompt in the chunks it always used and only the generated
tokens in pairs, and `--dump-steps` follows the speculative path, so the
tolerance was measured on it directly: a greedy generation without and with
`--mtp`, the logits of every step compared (same tokens, since the texts
agree). Twice: on the build that evaluated every draft it was sure of, and
on the final one, which also pauses (item 6 below) and so drafts other
steps on some texts:

| run | steps | top token differs | KL per step, mean | max | max \|d\| | final build: mean | max | max \|d\| |
|---|---|---|---|---|---|---|---|---|
| UD-Q4_K_M, essay | 300 | 0 | 1.5e-5 | 2.7e-3 | 0.72 | 6.0e-6 | 9.3e-4 | 0.70 |
| UD-Q4_K_M, code | 300 | 0 | 7.0e-6 | 1.3e-3 | 0.57 | 7.0e-6 | 1.3e-3 | 0.57 |
| UD-Q4_K_M, after 3000 tokens | 200 | 0 | 9.9e-8 | 1.7e-5 | 0.02 | 1.4e-8 | 4.1e-7 | 0.007 |
| antirez's, essay | 300 | 0 | 2.6e-8 | 4.7e-6 | 2.27 | 2.6e-8 | 4.7e-6 | 2.27 |
| antirez's, code | 300 | 0 | 7.5e-8 | 5.7e-6 | 1.10 | 7.5e-8 | 5.7e-6 | 1.10 |
| antirez's, after 3000 tokens | 200 | 0 | 9.7e-8 | 1.5e-5 | 0.02 | 4.3e-5 | 7.1e-3 | 1.26 |

(The three runs that did not pause give the same figures twice: the same
drafts, the same logits.)

**The tolerance recorded:** with `--mtp`, on 3200 steps of 12 runs, the top
token is the same as without; a step's distribution is within a KL of
7.1e-3 of the one without, and the mean KL of a run is 4.3e-5 at most. The
large differences of single logits on the BF16 file are mostly in tokens of
negligible probability, the KL being what it is. The reason is the one
above: two rows are summed in another order, and nothing in the engine can
make a batch of two round as a step does. For comparison, the model's
fused and unfused kernels differ by +0.13% ± 0.15% of perplexity
(section 9), and ds4's greedy text changed with its `--mtp` on one of two
prompts (section 12).

**A run and its repeat.** Which drafts are evaluated depends on the tokens
alone, but the pause of item 6 follows the session's own timings. Two runs
of one command can therefore pause at different steps (an essay of 300
tokens paused for 64 steps in one run and for none in two others), and
their logits then differ from each other within the tolerance above; their
texts were the same in every run made. `Q4_MTP_PAUSE=0` turns the pause
off: two runs of one command then gave bit-identical logits at every step
(a 3000-token context, 200 steps; an essay, 300 steps), and so did the two
pairs made with the pause on.

The text is the same without and with `--mtp` in all 20 pairs of runs
made, on both builds of the table: a code prompt on both files (400
tokens), an essay sampled at temperature 0.7, a chat, a 3000-token context
on both files (the QSA path), `GGML_METAL_FUSION_DISABLE=1`, `--force-qsa`,
a context that fills up (`--ctx 128`), `--prompt-cache` written and read
back (three runs), every draft evaluated and none (`Q4_MTP_PMIN=0` and
`2`), and the six runs of the table above. That the block itself is computed right is what the share of
right drafts says: 72 to 86% on an essay and 92 to 96% on code, as ds4's
70% and 91% on the same file (section 12), and 78% with `--force-qsa` as
without.

### What a cycle costs

Apple M2 Max, `Q4_PROFILE=1`, an essay prompt, 160 tokens, single runs on a
machine other programs were using:

| | UD-Q4_K_M | antirez's (BF16) |
|---|---|---|
| a decode step without `--mtp` | 14.5 ms | 22.4 ms |
| a pass of two tokens | 21.8 ms (1.50) | 29.5 ms (1.32) |
| the draft (the block, the head over 98304 ids, a round trip) | 1.9 ms | 2.8 ms |
| a pass of one token in such a session | as a step with `--no-ahead` (item 6 below) | |
| taking a draft back (GPU time of the copies) | 1.6 ms | |

So a cycle is 1.63 steps on the K-quant file and 1.44 on the BF16 one, for
1 + α tokens when a share α of the drafts is right: break-even at α = 0.63
and 0.44, before the copies of the wrong ones. Speculation pays on text the
block guesses well and costs on text it does not, and it pays more on the
BF16 file, where a step is mostly weights that two rows share.

Where the second row's 7.3 ms go on the K-quant file, kernel by kernel
(`tools/metal_cb_timing.diff`, one kernel per command buffer, so the sums
are larger than the passes: 17.0 against 27.5 ms):

| kernels | one token | two | |
|---|---|---|---|
| the five large mat-vecs (`attn_qkv_gate`, `output`, `ssm_out`, `attn_q`, `attn_output`) | 5.69 ms | 6.54 | +0.85: read once for both rows |
| the routed experts (three `MUL_MAT_ID` a layer) | 3.46 | 5.44 | +1.98: each token reads its own eight |
| the mixers' mat-vecs (`hc_*_down_inject`, `hc_*_up`) | 2.09 (the up ones fused with the silu and the gated sum) | 2.93 (1.22 + 1.35 + 0.37 for the gated sum) | +0.84 |
| the delta-net layer's small kernels | 0.62 (one fused chain a layer) | 1.28 + the copies below | |
| `CPY` (64) | in the chains | 0.72 | the convolution history twice a layer |
| `UNARY` (305 against 55), `MUL` (115/16), `SCALE` (175/4), `RMS_NORM+MUL` (98/3), `ADD` (72/3) | 0.34 | 3.86 | what patches 0003, 0004, 0006 and 0007 fuse for one token |
| attention (`FLASH_ATTN_EXT`, 10) | 0.25 | 0.70 | patch 0013's kernel is for one query row |
| the head's top-k | 0.01 | 0.32 | before the change below |

The second row is cheap where the theory says (the shared weights: +15%)
and dear in two places: the experts, which cannot be shared, and the small
kernels, which on one token run as the fused chains of sections 6 to 11 and
on two tokens run one by one. The fused kernels are written for one token
(their matchers test for it), so this is GGML work, not engine work: see
"Open" below.

### Adopted

1. **The two delta-net states written by the recurrence.** A pass with a
   draft needs the state after each of its two tokens. The first version
   took both from `ggml_gated_delta_net` with two snapshots and copied each
   to its cache (2.1 MB a layer, 30 layers, twice). The session's state
   cache now has two slots, `[S*S*H_v, 1, 2]`, and one copy node writes
   both: the shape GGML's `GDN_CACHE` fusion takes, so the recurrence's
   kernel writes the cache itself. The pass: 25.4 → 22.8 ms on the K-quant
   file, 34.7 → 29.7 ms on the BF16 one (single runs).
2. **The draft is picked among the first 98304 ids** (`Q4_DRAFT_VOCAB`),
   unless two of the last 32 tokens lie beyond them, and then among all:
   ds4's rule and numbers. The output matrix is the largest weight of a step
   (0.5 GB at Q8_0, 1 GB in BF16) and the block read it whole for a guess.
   The draft: 2.9 → 2.1 ms and 4.8 → 3.3 ms in the same build (1.8 and 2.7
   on a quieter run); the same drafts were right (39 of 57, 41 of 55).
3. **A top-k for each row.** GGML has a fast kernel for the top-k of one
   row of logits (patches 0008 and 0011) and the stock one for two: 323 µs.
   Two top-k nodes over views of the rows: 2 × 9.8 µs.
4. **Unsure drafts are not evaluated.** The draft graph also gives the
   probability of its pick (a softmax over the ids scanned, 95 µs). How
   often a draft is right, by that probability, on four texts (UD-Q4_K_M;
   a 3000-token Italian novel and code, greedy; a chat and an essay,
   sampled):

   | probability | novel | chat | essay | code |
   |---|---|---|---|---|
   | under 0.3 | 23% of 87 | 7% of 15 | 29% of 24 | 0% of 3 |
   | 0.3 to 0.5 | 40% of 43 | 45% of 31 | 28% of 36 | 67% of 6 |
   | 0.5 to 0.7 | 53% of 32 | 52% of 33 | 69% of 35 | 86% of 14 |
   | 0.7 to 0.9 | 55% of 20 | 62% of 29 | 78% of 27 | 81% of 16 |
   | over 0.9 | 93% of 27 | 95% of 73 | 98% of 58 | 99% of 116 |

   A draft under 0.3 is right one time in five, well under the break-even,
   so below `Q4_MTP_PMIN` (0.3) the token goes alone. From the costs above
   the gate is worth 0 to 3%, most where the drafts are worst: on the novel
   the drafts evaluated fall from 140 (43% right) to 87 (55% right).
   `Q4_MTP_PMIN=P` sets another threshold (0: every draft, 2: none).
5. **A graph slot for the pass of two**, beside the slots of the pass of
   one: with the gate the two alternate, and sharing a slot rebuilt the
   graph at every switch (19 builds in 160 tokens, now 6).
6. **A pause when drafting does not pay** (`mtp_score`). The gate does not
   save a text the block cannot guess: every token still pays its draft, a
   tenth of a step. After 3000 tokens of the novel, with the gate alone,
   `--mtp` decoded 12.3% ± 0.7% slower than without (8 ABBA blocks: 64.1
   against 56.3 tok/s on 128 tokens; 50 drafts evaluated, 60% right, 48
   left out). The
   session now keeps the account in its own times (running means; the first
   value of each is left out, it includes the compilation of the kernels):
   a draft that came out right gained a pass of one token; every draft
   cost its time, and an evaluated one the difference between a pass of two
   and a pass of one. Every 32 drafts it looks at their mean, and under
   0.05 of a pass (the account cannot time the copies that take a wrong
   draft back) it decodes without drafts for 32 steps, then tries again,
   each pause in a row twice the last, up to 256. On the novel 224 of 384
   steps then go without a draft and the loss is 4.7% ± 0.5% (the table
   below). The first version decided
   at every draft on a running mean of 16, and paused on the essay too,
   where drafting pays: 32 steps of 256 without a draft, +3.4% ± 0.9%
   instead of +8.6% ± 0.8% (8 blocks each). A mean of 16 drafts falls under
   zero by chance too often, and one of 32 still does now and then (the
   essay run of "A run and its repeat" above). A pass of one token in such a session costs
   what a step costs with `--no-ahead` (15.2 to 15.5 against 15.2 to 15.4
   ms, two runs each on a busier machine than the table above), so what a
   paused session still loses is the first layer ahead of time (section 10:
   1.4 to 2.3%) and the drafts of each new try.
7. **`q4 --bench` on a text, and as an ABBA of its own.** With `-p` or `-f`
   the benchmark's prefill is the prompt instead of its fixed tokens (how
   often a draft is right depends on the text). With `--mtp` it runs two
   sessions, without and with speculation, in blocks of four rounds in ABBA
   order inside one process, and prints the gain of each block and the mean
   with its standard error. Process-level ABBA could not resolve this
   feature on the day (a load average of 26 to 40 from other programs: a
   run took 90 s instead of 12).

### Measured

`q4 --bench --mtp -f PROMPT --bench-tg N --bench-reps 8`: 8 ABBA blocks
each (a block is four rounds: without, with, with, without), warm-up
excluded, greedy, Apple M2 Max, other programs running (load average 4 to
5 when each series began). Tokens per second; the drafts are those of one
round:

| file | text | prompt, generated | without | `--mtp` | gain | drafts evaluated, right | left out as unsure | steps in a pause |
|---|---|---|---|---|---|---|---|---|
| UD-Q4_K_M | essay | 18, 256 | 73.0 | 78.3 | **+7.21% ± 0.54** | 136, 78.7% | 13 | 0 |
| | code | 30, 256 | 74.0 | 87.7 | **+18.50% ± 0.20** | 130, 94.6% | 3 | 0 |
| | novel | 3000, 384 | 67.3 | 64.1 | **−4.73% ± 0.48** | 62, 59.7% | 61 | 224 |
| antirez's (BF16) | essay | 18, 256 | 49.8 | 64.2 | **+28.97% ± 0.81** | 132, 85.6% | 11 | 0 |
| | code | 30, 256 | 51.4 | 70.7 | **+37.35% ± 0.40** | 133, 92.5% | 0 | 0 |
| | novel | 3000, 384 | 47.8 | 47.7 | −0.18% ± 0.51 | 115, 60.9% | 71 | 128 |

The gain is the text's and the file's, as the costs said. On the BF16 file
a second row costs a third of a step and the break-even is 44% of right
drafts: +29% on prose, +37% on code. On the K-quant file it costs half a
step and the break-even is 63%: prose, at 79%, gains 7%, code 18%. On a
text the block cannot guess (an Italian novel after 3000 tokens of it, the
sparse-attention regime) the K-quant file loses 4.7% even with the pause,
which is what the drafts of every new try and the first layer ahead of
time cost; the BF16 file is even.

The essay and code rows do not pause, so they are the same code as the
series made before item 6, on a busier machine (load average 13 to 40):
+8.63% ± 0.80, +17.52% ± 0.49, +28.21% ± 0.58 and +34.96% ± 0.68. The two
series differ by more than their standard errors on two of the four: the
error of a series is the spread of its blocks, not of the machine's days.
Read the gains to about two points.

**Why it stays an option.** It loses on some texts on the file q4 is
measured on, and its logits carry the tolerance above, which is the user's
to accept as a default. With `--mtp` on code q4 decodes this file at 87.7
tok/s against 74.0 without.

### q4 and ds4, both with speculation

Section 12 put the two engines side by side without it. The same file
(antirez's), the same two prompts as raw text, greedy, 256 tokens, context
2048, each engine's own command and its own count of tokens per second
(`ds4 --raw --prompt-file F --temp 0 -n 256 -c 2048 [--mtp]` at `807d81a`,
`q4 -f F -n 256 --temp 0 --ctx 2048 [--mtp]`); two runs each in mirrored
order, not ABBA blocks:

| | ds4 | ds4 `--mtp` | q4 | q4 `--mtp` |
|---|---|---|---|---|
| essay | 37.2, 36.6 | 51.8, 51.3 | 45.2, 48.3 | 60.5, 60.4 |
| code | 37.0, 36.9 | 55.6, 53.7 | 48.1, 44.4 | 64.6, 63.7 |

ds4 gains more from its speculation (+40% and +48%) than q4 does (+29% and
+39%): its cycle costs 1.23 steps (section 12), q4's 1.44. q4 is ahead
either way, by a quarter without speculation and by 17% with it on both
prompts. The command's count includes the first steps, where graphs are
built and kernels compiled, so it reads lower than the benchmark's rounds
(60.5 against 64.2 tok/s on the essay).

The two engines write the same code completion, character for character
(794), and essays that agree for 360 characters and then part ways (other
kernels, a near-tie). Each engine's text was the same without and with its
`--mtp` on both prompts.

### Open, by expected gain

1. **Fused kernels for two tokens** (GGML: patches 0003, 0004, 0006 and
   0007 generalized from one token to two, and 0013 to two query rows).
   In the listing above the element-wise kernels, the delta-net chain, the
   copies and the attention cost a pass of two 5.3 ms more than a step
   (3.5, 0.7, 0.7 and 0.45); fused as on one token they would cost little
   more than there. Single-kernel times overstate what overlaps in a real
   pass, so say 3 ms of the 21.8: a cycle of 1.43 steps instead of 1.63 on
   the K-quant file, +14% on every text (an estimate, not a measurement).
   Each is a kernel to write and to prove bit-identical to the stock
   kernels on two tokens, as the one-token ones were.
2. **Taking a draft back without copies.** 1.6 ms of GPU for each wrong
   draft, 1.2 of it the 30 delta-net states (2.1 MB each through the stock
   copy kernel, one element a thread). Either the state's two slots change
   roles instead (a graph variant per role), or the pass keeps the state
   before the draft and replays the draft when it is chosen
   (`ggml_gated_delta_net_ext`'s pending tokens, which the first version
   set aside because every later pass must then replay). 0.3 ms a cycle at
   28% of wrong drafts, 0.7 ms at 57%.
3. **One copy of the convolution history instead of two** (a history one
   column longer holds both states): 30 dispatches of 11 µs in a pass of
   two, about 0.3 ms, if the one-token chain of patch 0007 still matches
   the longer cache.
4. **The first layer ahead of time while a session does not draft.** A
   token that goes alone (in a pause, or after an unsure draft) could start
   its first layer during sampling as without `--mtp`: section 10's 1.4 to
   2.3% of those steps, up to two of the 4.7 points the novel loses (an
   estimate).
   It needs the graphs of section 10 with the block's rows appended, and
   the proof that they run after a draft was taken back.

### Rejected

- **The block's cache rows only where no draft wrote them.** The draft
  graph writes the row of its own cell, so a pass after it could skip that
  row. The rows are about 0.2 ms at the end of a pass (the projection is
  51 µs, the rest small kernels), half of which would remain in a pass of
  two: under 1%, for a second set of position inputs.
- **The one-token mixer chains twice instead of the two-token kernels.**
  From the kernel times: two fused chains (2 × 33 µs for a mixer and its
  combine) plus the two concatenations a layer needs to batch the mat-vecs
  cost what the unfused two-token kernels cost (about 135 µs a layer either
  way).
- **The whole pass as two chained steps** (all one-token kernels): no
  weight is shared, so a cycle is 2 steps and a draft.
- **Another shape for the copies** of item 2: GGML's copy kernel runs one
  thread per element whatever the shape (256 threads a group), 40 µs for a
  2.1 MB state.

## 14. Speculative decoding with drafts copied from the context (2026-12-09)

The agent's model edits files it has read, names again what it named, quotes
tool output: much of what it writes is already in its context. So a draft
need not come from the model. `--copy` (off by default, not with `--mtp`)
looks up where the context last said what it ends with, and the tokens that
followed there are the draft (prompt lookup decoding: Yang et al., "Inference
with Reference", 2023; Saxena's prompt-lookup-decoding, 2023; llama.cpp's
`lookup` example). Nothing is asked of the model for it, so a draft costs no
graph, and it can be long: a pass carries up to seven.

**How it runs** (`src/qwen4.c`, "Drafts copied from the context" and the
session):

- The index: one hash table of every n-gram of 2 to 8 tokens of the context,
  to the last position it ended at, filled one position behind the context.
  A lookup tries the eight-token suffix, then shorter ones, and checks each
  hit against the tokens (a collision can lose a match, never make a wrong
  one). zlib's hash chains over pairs were set aside: on long conversations
  the chain of a common pair is thousands long, and a capped walk misses
  the long match deep in it, which is the one that pays.
- How many drafts a pass carries is a rule, not a constant. A pass of r rows
  costs C(r) passes of one, a take-back u; with P_j the chance that the
  first j drafts are right, a pass with k drafts gives 1 + P_1 + ... + P_k
  tokens for C(k + 1) + u (1 - P_k). The best long-run rate (renewal-reward)
  is reached by maximizing, at every pass, P_1 + ... + P_k - lambda (C(k + 1)
  - C(1) + u (1 - P_k)) with lambda the rate so far (Dinkelbach's method for
  a ratio of sums), k = 0 when nothing is positive. For one draft this is
  the rule Quaerens proved for the MTP block (verify iff p (tau + u) >
  c2 - c1 + u, and the bar rises as decoding gets faster). The P_j are
  counted by class (the suffix matched, 2 to 8 tokens, and whether the last
  draft was right in its first token), from every draft found, the ones the
  rule left out too: the tokens decoded after a pass say how much of its
  draft was right either way. No clock: C is a table (below), lambda is
  counted in passes of one, and two runs of one command make the same
  passes.
- A pass of k + 1 rows leaves the recurrent states after every row:
  `ggml_gated_delta_net` with k + 1 snapshots, written straight into a
  cache of eight slots by GGML's `GDN_CACHE` fusion (its kernel writes slot
  s when s tokens are left, for any count), and the inputs of the two
  convolutions, from which the history as it was b tokens back is a view.
  Taking back b drafts is one small graph per b, queued. Each row gets its
  own top-k (the one-row kernel). This is section 13's path with k drafts
  instead of one: for one draft it builds the same graphs, and `--mtp` gave
  the same logits as before bit for bit (below).
- The first layer ahead of time (section 10) stays on for the passes of one
  token: it saves and restores the first slot of layer 0's state.
- Snapshots (`--prompt-cache`) of such a session carry version 4.
- `Q4_COPY_K=K` makes every draft found go, K tokens of it at most (for
  measuring passes); `Q4_PROFILE=1` also prints the decode passes by rows,
  the take-backs, timed one by one, and the record of the drafts found: how
  many were right in their first j tokens.

### Exactness (rule 3)

UD-Q4_K_M, greedy unless said, 200 steps each, `--dump-steps` compared row
by row against the build before this work:

| run | against | identical rows | top token differs | KL mean | KL max | max \|d\| |
|---|---|---|---|---|---|---|
| code rewrite, no option | before | 200 of 200 | 0 | 0 | 0 | 0 |
| code rewrite, `--mtp`, `Q4_MTP_PAUSE=0` | `--mtp` before | 200 of 200 | 0 | 0 | 0 | 0 |
| code rewrite, `--copy` | no option, before | 10 of 200 | 0 | 4.7e-7 | 2.1e-5 | 2.86 |
| essay, `--copy` | no option, before | 60 of 200 | 0 | 4.3e-5 | 5.8e-3 | 2.57 |
| essay sampled at 0.7, seed 7, `--copy` | no option, before | 200 of 200 | 0 | 0 | 0 | 0 |
| code rewrite, `--copy --no-ahead` | `--copy` | 200 of 200 | 0 | 0 | 0 | 0 |
| code rewrite, `--copy`, a second run | `--copy` | 200 of 200 | 0 | 0 | 0 | 0 |

The texts were the same in every pair. The sampled essay found no draft
worth a pass, so its steps are the plain ones. Without the option and with
`--mtp` nothing changed. With `--copy` the logits after the first pass with
drafts come from batches, as with `--mtp`, and stay within section 13's
tolerance (KL of a step at most 7.1e-3, top token unchanged); the larger
differences of single logits are in tokens of negligible probability, the
KL being what it is.

### What a pass costs

`Q4_PROFILE=1 Q4_COPY_K=K`, the code rewrite, one run per K, a load average
of 40 to 50 from other programs (so about ±10%): the mean pass of r rows,
and its ratio to the passes of one row of the same run.

| rows | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|
| ms | 22.8 | 30.1 | 32.0 | 37.2 | 38.2 | 43.5 | 42.9 |
| ratio | 1.51 | 1.73 | 1.81 | 1.89 | 2.19 | 2.06 | 2.41 |
| the table (`copy_rows_cost`) | 1.503 | 1.697 | 1.807 | 1.938 | 2.069 | 2.207 | 2.338 |

The line fitted through the ratios, 1.94 + 0.134 (r - 5), is within 2.5% of
the table, which is section 13's estimate (the prefill of r rows and the
head of every row) and stays. A take-back, timed alone: 2.3 to 4.6 ms, 0.15
to 0.23 of a pass of the same run with the round trip in; u = 0.15.

### What it gains

`q4 --bench --copy -f PROMPT --bench-tg 200 --bench-reps 8`, greedy, 8 ABBA
blocks in one process each, the load average 35 to 50 from other programs
(76 by the essay's end): the means, which the load lowers on both sides.

| text | without | `--copy` | gain | drafts a pass with drafts, right |
|---|---|---|---|---|
| two C functions rewritten with `n` renamed (249 tokens) | 57.8 tok/s | 117.2 | +103.4% ± 4.1% | 7.0, 69.5% |
| a README section quoted and explained (262 tokens) | 55.7 | 61.3 | +10.3% ± 2.1% | 5.5, 29.5% |
| an essay from one line (23 tokens) | 51.5 | 52.6 | +2.4% ± 1.2% | 2.8, 40.9% |

Of the 200 tokens of the rewrite, 32 passes give 187: the model chose 155
of the 223 drafts. Even at three right in ten, the quote gains a tenth: its
passes with drafts give 2.6 tokens each, for what a pass of six or seven
rows costs, about two of one. The essay has nothing to copy, and the rule
drafts at 8 of its 200 steps. The first block of each text drafts other
steps than the rest: the record of how often drafts are right carries over
between the blocks of a session, as between the conversations of a chat.

### Open

1. **With `--mtp`.** Today a pass carries the drafts of one of them. Where
   the context offers no draft that pays, the MTP block's could go; the
   rule's value of each says which. The block's cache rows would then be
   written at every pass, and the first layer ahead of time would go.
2. **Taking drafts back without copies**: a pointer to the slot that holds
   the state, instead of copying it to the first one. It saves u = 0.15 a
   take-back (about 2% on the rewrite) and lowers the bar for long drafts,
   but every graph reads its state from one place, so it needs a graph for
   each slot or views that move.
3. **More than seven drafts.** A rewrite copies runs much longer than
   seven tokens. Passes of more than eight rows use GGML's matrix-matrix
   kernels instead of the mat-vec ones: a build with Q4_COPY_MAX = 15 and
   `Q4_COPY_K=15` timed a pass of 16 rows at 3.83 and 4.01 passes of one
   (the line through the smaller passes says 3.41). On the rewrite, 7 of 22
   drafts found were right for 15 tokens, 11 for 7: fifteen drafts pay
   there only below 3.90 (the rule's value at the rate 2.03), so they are
   even; on the quote no draft found was right past ten tokens.

## 15. Final-layer prefill and sparse graph inputs (2026-12-10)

For a prefill chunk with zero output rows, the final attention layer updates
the K, V, raw indexer and pooled indexer caches. Once those writes are in the
graph, the next chunk can use their results. MTP still needs the layer's
output to prepare its own state. Tracing also keeps the full attention path.

GGML graph counts for 512-token chunks of the UD-Q4_K_M model, with MTP off
and a 4096-cell context, agree with the dependency sets checked by Quaerens:

| First cell | Attention path | Final-layer nodes before | After | Cache writes after |
|---:|---|---:|---:|---:|
| 0 | Dense | 59 | 42 | 4 |
| 2048 | Sparse | 69 | 42 | 4 |

These counts include views and precede Metal fusion. With output rows
requested, the graph keeps flash attention. The last rows of the attention
output, inject weights and residual are views starting at row
`T - n_out`, each with the source tensor's stride. This removes three
`GET_ROWS` operations and the upload of their common index vector.

Each sparse graph slot initializes its pool member indices, indexer weights
and zero keep mask when its input buffer is allocated. At 4096 key cells,
1088 padded pools of four cells and four indexer heads, reusing a one-token
graph saves three input writes totaling 25,616 bytes per pass.

On the M2 Max, the old and new builds produced byte-identical full-vocabulary
logits and greedy output for dense and sparse prefill and MTP decoding.
A 35-token forced-sparse prompt also produced an identical 66,966,392-byte
cache snapshot. On CPU and Metal, suffixes of one, four and eight rows from
eight-token batches matched the previous build bit for bit before and after
a session reset. With Metal fusions disabled, the last-token logits at 2300
tokens matched llama.cpp on all three paths in `tools/compare.sh`: a dense
prefix followed by sparse attention, forced QSA, and forced QSA with MTP.
End-to-end throughput has not been measured for these changes.

## 16. Sharing embedding rows across the four residual streams (2026-12-10)

PLE projects one value vector per token. All four streams read that vector
before applying their respective gates. The MTP input projection also reads
one normalized token embedding for all four streams before concatenating it
with four distinct hidden states. In each graph a read-only GGML view now
holds the original token stride and sets the stream stride to zero.

For component `i`, stream `s` and token `t`, the packed repeat puts the
component at `(4*t+s)*2048+i`. Quaerens proved that dividing this index by
8192 gives `t` and taking its remainder modulo 2048 gives `i`, over the
valid index ranges. The shared view directly addresses `2048*t+i` in a
packed input. Its byte address with arbitrary component and token strides
`a` and `b` is `t*b+s*0+i*a = t*b+i*a`. The independent checker accepted
the address and bounds certificates and a counterexample for the incorrect
nonzero stream stride.

Each eliminated `REPEAT` previously produced 32 KiB of F32 data per token
(16 MiB for a 512-token chunk). This is the size of the eliminated operation's
output. GGML can reuse storage across operations. On the M2 Max, greedy
tokens and full-vocabulary logits at each generated step matched the prior
build byte for byte for Metal dense prefill (542 input tokens), sparse prefill
(2625), forced sparse attention with MTP (107) and CPU with MTP (18).
The incremental change in time to first token and decode throughput remains
unmeasured.

## 17. Reading the first member of a sum in place (2026-12-10)

The QSA pool starts its ordered sum at member zero. The trunk's output
mixer similarly starts at stream zero. Both tensors already have contiguous
components within a row. GGML addition accepts the original stride between
rows, so the first addition reads the slice directly. Subsequent additions
run in the same order. For pool width `k` and component width `d`, the offset
of component `i` of member `s` of group `t` is `(t*k+s)*d+i`.
Quaerens and its independent checker confirmed the stride calculation and
its bounds. For a pool of four 128-component rows, using a row stride of
128 instead of 512 already reads the wrong element at group 1, component 0.

On UD-Q4_K_M, a graph with MTP and 512 input tokens starting at cell 2048
gave the following counts before Metal fusion. Output bytes are summed
over the eliminated `CONT` nodes.

| Output rows | Copy nodes before | After | Output bytes eliminated |
|---:|---:|---:|---:|
| 0 | 21 | 10 | 726,528 |
| 1 | 22 | 10 | 734,720 |
| 512 | 22 | 10 | 4,920,832 |

Greedy tokens and every generated logit matched the preceding build on
the four CPU and Metal cases in section 16. These counts quantify graph
work. The effect on end-to-end throughput remains unmeasured.

## 18. Byte-pair encoding of long pre-tokens (2026-12-10)

For a pre-token longer than the existing 256-byte stack buffer, the tokenizer
keeps the surviving symbols in input order and stores the minimum merge rank
in a binary tree. Starting at the root and taking the left child when the
ranks tie finds the same leftmost pair as a scan. Merging into the left
symbol removes the right symbol and changes at most two surviving edges.
Short pieces use the original stack scan. If the tree cannot be allocated,
the original scan also handles long pieces.

For `n` bytes and `m` merges the tree looks up at most `n-1+2*m` pairs in
the vocabulary. It uses linear scratch space and up to logarithmic tree
work per merge. Quaerens CS checked selection of the lower rank, selection
of the left index on ties, and preservation of a disjoint edge after a
splice. The array case has ten checked verification conditions. Quaerens
Math certified the lookup bound's induction step and its upper bound of
`3*(n-1)`. These proofs cover the stated operations and bounds.

Instrumented C runs using the UD-Q4_K_M vocabulary counted calls to
`merge_find`. Both versions produced the same token IDs.

| 4096-byte pre-token | Result tokens | Scan lookups | Tree lookups |
|---|---:|---:|---:|
| Repeated letter a | 512 | 8,256,255 | 11,257 |
| Repeated eight-letter sequence abcdefgh | 512 | 8,256,255 | 11,257 |
| Pseudorandom lowercase letters | 2162 | 6,052,680 | 7,962 |

A differential test against the old scan agreed on 2500 cases using
synthetic merge tables, including overlapping candidates, ties, higher
priority merges created by earlier merges, and lengths around 256 and 512.
It also passed with AddressSanitizer and UndefinedBehaviorSanitizer.
The `long_pieces` tokenizer regression in `tools/compare.sh` combines
threshold lengths, repeated letters, whitespace and a special token.
llama.cpp and both q4 builds gave the same 624 tokens. An eight-token MTP
continuation had byte-identical full-vocabulary logits at each step.
This change affects tokenization before model evaluation. Decode throughput
is outside its scope.

## 19. Reusing the sampler's weights at unit temperature (2026-12-10)

The chat's thinking preset uses a temperature of 1, top-p of 0.95 and up to
20 candidates. Top-p already computes each unnormalized weight. At unit
temperature the final draw can sum the retained prefix of those weights
in the original order. With top-p disabled, only the final draw needs
weights at all. The sampler advances the random generator exactly once per
draw as before.

Calls to `expf` counted in the old and new C samplers for twenty equal
candidate logits and top-k 20:

| Temperature | Top-p | Before | After |
|---:|---:|---:|---:|
| 1.0 | 0.95 | 39 | 20 |
| 0.7 | 0.95 | 39 | 39 |
| 1.0 | 1.0 | 40 | 20 |

Across 18,000 candidate sets the token and all four words of the random
generator matched the preceding build. The cases included ties, special
floating-point values, presence penalties and several filters. Three
24-token MTP continuations with different sampling configurations produced
identical tokens and full-vocabulary logits at each step. The reduction in
host math calls has no measured end-to-end speedup yet.

## 20. Updating the changed interval of a one-token attention mask (2026-12-10)

A dense mask opens the prefix through the current token. The sparse pool
mask opens the prefix of complete pools. Each graph slot owns the buffer
for one of these masks. On first use the engine writes the full mask. On
reuse of a one-token graph it writes only the interval between the previous
and current prefix lengths. A backward move closes that interval. Equal
lengths require no write. A rebuilt slot receives a fresh full mask.
Multi-token graphs write the whole mask once for the batch.
For a reused one-token mask, Quaerens derived the exact cost in a model
charging two bytes per changed cell: moving the visible prefix from
`a` to `b` uploads `2*abs(b-a)` bytes. Its independent checker accepted
the end-to-end cost certificates for both directions.

In a forced-sparse Metal run with MTP, a 107-token prompt and a 40-token
greedy continuation, instrumentation counted 60 pool-mask uploads and
23,168 bytes before, and 48 uploads and 18,882 bytes after. Both runs
accepted 12 of 18 evaluated drafts and produced the same output. A CPU
buffer test checked the contents, upload count and byte count of 1080 mask
transitions, including repeated positions, rewinds, saturation and widths
of one. Dense and sparse Metal runs and CPU runs produced byte-identical
full-vocabulary logits at each generated step. Throughput has not been
measured for this change.

## 21. Uploading projected image rows directly (2026-12-10)

The vision projector provides a packed array of embedding rows. The backend
input upload copies the bytes synchronously. The CS optimizer found
`y := x` for the two assignments `t := x; y := t` when only the backend
word `y` is observed, and its checker accepted the transformation.
Inspection of the C caller confirmed that the image array stays live for
the upload and the host scratch array has no subsequent reader before
text embeddings overwrite it. Image batches now use the projector's rows
as the upload source.

The 300 projected rows of the 640-by-488 reference image previously passed
through an extra host copy of 2,457,600 bytes. With 16-token batches and
forced sparse attention with MTP, and with ordinary 512-token batches,
both builds produced identical greedy continuations and full-vocabulary
logits on all eight generated steps. The saved byte count describes the
input transfer. Its contribution to time to first token remains unmeasured.

Across all changes in sections 16–21, a 34-token Italian coding prompt
using MTP, temperature 1, top-p 0.95 and seed 77 gave the same 48 sampled
tokens as the build preceding section 16. The 47,677,440 bytes of per-step
full-vocabulary logits matched. The comparison used `Q4_MTP_PAUSE=0` so
that elapsed time could not change when drafting paused.

## 22. Reusing the last PLE n-gram window in a batch (2026-12-10)

The PLE table lookup depends on a token and its preceding tokens. Once
the entire longest window lies inside a run of one token ID, later windows
in that run have identical inputs for every hash head. The image projector
uses the same PLE token ID for all image cells. A text batch can also end
with a run. At the end of each batch the host gathers the first complete
window in the run and copies its already converted F32 group to the
remaining positions. It checks up to `ple_ngram - 1` preceding cells so a
run can continue across chunk boundaries.

On the 300-cell reference image, instrumentation counted the PLE table
rows submitted by the image batches on the M2 Max. Each row has 128
components. Each token normally gathers 16 rows.

| Batch setting | Image batches | Table rows before | After |
|---|---:|---:|---:|
| 512 | 1 | 4,800 | 48 |
| 16, forced QSA and MTP | 19 | 4,800 | 336 |

Both runs produced identical greedy tokens and full-vocabulary logits at
each of eight decode steps. A mixed text prompt including repeated end
tokens also matched llama.cpp on Metal with eight-token chunks. The old
and new CPU builds agreed across six MTP decode steps. An exhaustive
comparison of 708,588 batch windows over three token IDs, including EOS,
checked every reused row ID against the original hash for n-gram lengths
two through four. The elapsed-time gain remains unmeasured.

## 23. Reusing full Metal tiles in the PLE key and value projections (2026-12-11)

The PLE key and value depend only on a column's n-gram embedding. Identical
columns in a large batch can share those projections. Projecting just the
one to three distinct columns of the reference image changed the result
on the M2 Max. The narrower matrix selected a different Metal kernel.
Widths of 16 or fewer also changed values compared with a 300-column
matrix for real BF16 weights and the repeated image input.

The engine now keeps the mixed prefix rounded up to a whole tile, the first
full tile of identical columns, and the original partial end tile. Remaining
full tiles project through a row index that preserves their lane. Both
matrix products keep their kernel and their trailing boundary conditions.
The row index expands both outputs before the key norm and the
token-dependent gates. CPU, tracing and unsupported weight types retain the
full matrix. SIMD-group kernels use 32-column tiles. A period of 128 covers
the Tensor API and the SIMD-group fallback on devices configured for it.

| Input on M2 Max | Batch columns | Columns per key or value projection |
|---|---:|---:|
| Reference image | 300 | 76 |
| Repeated text after a mixed prefix | 512 | 64 |
| Repeated text, continuation batch | 512 | 32 |
| Repeated text, continuation with an incomplete tile | 293 | 37 |

For the reference image the input upload shrank from 2,457,600 to 622,592
bytes, plus a 1,200-byte index when the graph is built. Both projections
computed 224 fewer columns and each now has a gather to restore 300 outputs.
These are operation and transfer counts. Time to first token and decode
throughput were not benchmarked on an idle system.

Each output word of both projections matched the full matrix in 68
mixed-prefix and constant-suffix configurations using the SIMD-group kernel,
with fusions enabled and disabled. A further 28 configurations matched with
the Tensor API explicitly enabled on the same M2 Max. End-to-end comparisons
with the preceding build matched the full vocabulary on all eight generated
steps with the image, repeated text, forced QSA and MTP. A 63-token batch
and a CPU run exercised the full-width path. Quaerens checked the tile
bounds, lane and partial-tile identities, the difference in column counts,
and five verification conditions for the identical array reads. The
floating-point equivalence was checked on the actual Metal backend.

## 24. Updating short multi-row speculative attention masks (2026-12-11)

Section 20 updated only the changed interval in a single-row mask. A pass
that verifies MTP or copied drafts has one to eight rows. Its graph now
retains a prefix length for each row. When the slot is reused, the engine
opens or closes precisely the changed interval of each row. A new graph
receives the complete mask in one transfer. Larger prefill batches continue
to write once per batch.

Instrumented runs on the M2 Max counted the bytes and backend writes for
the affected mask, including its initial fill and any subsequent rebuilds.

| Run | Generated tokens | Bytes before | Bytes after | Writes before | Writes after |
|---|---:|---:|---:|---:|---:|
| MTP, dense, 107-token prompt | 40 | 75,530 | 58,270 | 60 | 77 |
| MTP, forced QSA, same prompt | 40 | 18,882 | 14,566 | 48 | 49 |
| MTP, 2,418-token prompt, sparse portion | 20 | 500,490 | 477,468 | 17 | 17 |
| Copied drafts, forced QSA, 104-token prompt | 32 | 15,778 | 14,794 | 23 | 30 |

All generated tokens and full-vocabulary logits matched the preceding build
on each step. Smaller writes can increase the number of calls. An idle
end-to-end timing is still needed to quantify their effect on decode speed.
An independent CPU buffer comparison checked the contents, bytes changed
and number of writes across 3,960 dense and sparse transitions, including
rewinds, row saturation, identical positions and both eight-row tracked
graphs and ordinary nine-row graphs. Quaerens checked row bounds,
disjointness, the byte bound for two rows and the verification conditions
for an unchanged neighboring array cell.

The same regression exercise exposed a pre-existing CPU-only MTP failure.
Taking back a draft queues a state restoration, and rebuilding a graph can
wait for it. The wait previously received a null GPU backend in CPU-only
sessions. It now synchronizes the active backend. A 12-token prompt with
four-token chunks rejected two of three evaluated drafts. All six steps
matched an independent build that explicitly ran rollback synchronously.
The reference script also compares CPU MTP with dense and sparse attention
on that prompt.

## 25. Moving PLE key normalization before row expansion, rejected (2026-12-11)

Normalizing the compact PLE key before expanding it would reduce the number
of stream rows normalized on the reference image from 1,200 to 304.
Quaerens certified the row-count identity and equality of the weighted
products given equal inputs and equal inverse RMS factors. A direct
six-variable formula including the square root was unsupported.

The weighted keys matched bit for bit in isolation on 68 SIMD-group shapes
with fusions on and off, and on 28 Tensor API shapes. The complete model
also matched the previous build across eight steps with Metal fusions off.
With the default fusions, all 248,320 logits at the first generated step
changed on the image. The largest absolute difference at that step was
2.3420, although the eight greedy tokens still matched. The deployed graph
continues to expand the key before normalization.

## 26. Omitting empty tail inputs at a complete sparse pool (2026-12-11)

A single token that completes a QSA pool sees all its cells through the
pool selection. The extra tail starts at the next cell. The old input
contained only out-of-range sentinels. GGML accepts an absent extra input,
so the graph slot dedicated to such positions omits its allocation and
upload. Speculative multi-token batches can have different tails by row
and retain the input. The eager pooling override also retains it because
its graph slot serves positions on both sides of the boundary.

Quaerens checked the boundary condition and refuted applying it one cell
later. Comparing the old two conditions with an explicit skip using
`--cs --verify` returned `equivalent_cost_unknown` for the observed mask
word. The exact table below counts transfers from instrumented binaries.

| Run | Generated tokens | Tail writes before | After | Bytes before | After |
|---|---:|---:|---:|---:|---:|
| MTP, forced QSA, 107-token prompt | 40 | 60 | 48 | 2,172 | 2,028 |
| Copied drafts, forced QSA | 32 | 35 | 28 | 1,788 | 1,704 |
| Single-token decode, natural QSA, 2,300-token prompt | 16 | 17 | 13 | 3,216 | 3,168 |
| CPU MTP, forced QSA | 6 | 13 | 12 | 300 | 288 |

Compared with the preceding build, each generated token and every word of
the full-vocabulary logits matched. The natural-QSA run matched with fused
QSA selection enabled and with all Metal fusions disabled. The eager
pooling control still performed 26 writes totaling 1,596 bytes in both
builds. No change in elapsed decode time has been established.

## 27. Copying recurrent state four words per Metal thread (2026-12-11)

When a speculative pass is rolled back, each DeltaNet layer restores a
2 MiB state. Patch 0014 copies four F32 bit patterns per thread for
contiguous disjoint ranges of at least 2 MiB, aligned to 16 bytes and
containing a whole number of vectors. For one such state the Metal grid
shrinks from 524,288 scalar elements to 131,072 vector elements.
`GGML_METAL_COPY_WORDS4=0` selects the original copy kernel.

On the M2 Max, a graph of 30 copies of 2 MiB took 5.77 ms with the
original kernel and 2.42 ms with the vector kernel (medians of the two-run
arm means across eight ABBA blocks, six warmups per run). All eight blocks
favored vector copies. At 4, 32 and 256 KiB only six of eight did, so the
smaller sizes keep the original dispatch. In a separate end-to-end trial
of the prototype that included the smaller sizes, a 107-token prompt and
64-token MTP decode gave 68.32 and 68.91 tok/s, with paired changes ranging
from −1.55% to +4.64%. These runs shared the machine with other jobs.
The effect on interactive generation speed remains unresolved.

Quaerens checked the coverage and separation of the four lanes and the
verification conditions for copying a word between disjoint ranges.
The off-by-one control produced a counterexample. Both runtime settings
passed 448 copy cases including misaligned views, signed zeros, signaling
NaNs and adjacent cells. The dispatch regression also exercises reversed
address order and a noncontiguous source.

## 28. Restoring a prompt into a fresh session (2026-12-11)

New sessions already zero their cache buffers. A reset skips this write
while the buffer is known to be clean. Evaluation and snapshot uploads mark
it dirty before they can write, including a partial upload that fails.
Loading the token prefix now reads its contiguous IDs in a single call.

For a 300-token prompt, 512-cell context and MTP, a fresh cache hit went
from two clears of 145,902,336 bytes to one. The 299 saved token IDs went
from 299 calls to `fread` to one. A cold start still clears once. Across
a sequence of restores, partial failures and resets, the count fell from
12 to five on CPU and Metal. Snapshot files matched byte for byte, and
all six generated steps matched at every vocabulary entry. These are counts
of avoided operations. The cost in milliseconds depends on the device and
file cache.

Given that a clean flag implies an all-zero word, Quaerens checked that
reset returns zero, including after a partial write. Dropping the
clean-state precondition yielded a counterexample. It also checked the byte
index and capacity bounds for bulk token reads.

## 29. Reusing the first token embedding across evaluations (2026-12-11)

The MTP block and the trunk often request the same token embedding one
after the other. The session keeps the token ID associated with the
first converted row in its host buffer. A matching ID reuses that row.
Other rows in the batch are converted as usual. Position and image data
are supplied separately.

| Input and decode mode | Steps | Host embedding conversions before | After |
|---|---:|---:|---:|
| 107-token prompt, MTP | 40 | 181 | 153 |
| Same prompt, forced sparse attention and MTP | 40 | 181 | 153 |
| Repeated text across 8-token chunks | 6 | 176 | 150 |
| Copied drafts, forced sparse attention | 20 | 124 | 124 |
| Image and text, MTP | 6 | 20 | 16 |
| CPU, MTP | 6 | 25 | 20 |

Across all 118 generated steps the token output and every vocabulary logit
matched the preceding build. Quaerens checked the word lookup under the
cache invariant and refuted a lookup without it. With an explicit counter
for conversions on a hit, its optimizer independently removed the counted
operation and certified the cost reduction from one to zero. A change in
tokens per second has yet to be established.

### Reproducing the Quaerens checks

The [arithmetic checks](optimization-math.tex) and
[program checks](optimization-programs.tex) reproduce the Quaerens
results in sections 16–29. Run the former through `build/mathresearcher`
and the latter through `build/mathresearcher --cs`, each with
`--certificates FILE`, then run `build/checker FILE`. The two inputs
deliberately include twelve false claims in total to exercise the negative
controls. The checker accepted 50 arithmetic certificates and 66
certificates for programs, transformations, verification conditions and costs.

## 30. Reusing the SFT prompt for alternative replies (2026-12-14)

The optional `--sft-share-prompts` path takes a single in-memory snapshot
per preferred reply with alternatives. It retains all recurrent tensors
and only the live rows of the attention and pooled key caches. Token and
position prefixes already remain in place when appending an answer. The
next branch clears the previous answer's state before restoring the
snapshot. The prompt excludes the final input token so the first target
logit is evaluated independently in each branch.

On an existing feature cache the default replay reproduced the original
six training epochs and the selected weight checksum at epoch three
(validation NLL 0.152369). Replay bypasses snapshot creation.

A separate cold comparison collected features for 26 replies. The shared
run evaluated 11 prompts and restored their state for 15 alternatives.
The feature files and all epoch metrics matched the control byte for byte.
Neither run improved the initial validation loss, so neither exported new
weights. Both builds then used the same starting adapter and produced
identical greedy first actions on six requests. This comparison leaves
exported weights from a cold run untested. The optimization is disabled
by default. No throughput improvement has been established.

## 31. Mistral 5 Nano candidate selection (2026-12-20)

The M2 Max ran `NemoChonk-Nano-95B-A7B-Preview-Q8_0-MXFP4.gguf` with
Metal from the local DS4 checkout at `dd23541`. Both versions of q4 used
the same DS4 kernels. The old bridge called `ds4_session_top_logprobs`
at every step and discarded the log probabilities. This searched up to
k slots per token and evaluated a softmax over all 262,144 scores.

Like DS4's generation path, q4 now selects candidates from raw logits.
Once k slots are full, one cutoff comparison usually suffices. Equal
scores keep the lower token ID first. The sampler still applies the same
penalties, filters, temperature and random draws. When the caller requests
the logits, selection uses that copy. Otherwise each session reuses a
single 1 MiB buffer allocated on first use.

### Measurements

An instrumented `q4 --bench` switched between the saved bridge (A), the
new bridge (B) and DS4's GPU-only `ds4_session_eval_argmax` (C). The model
stayed loaded, with a session reset before each run. Each variant had an
untimed warm-up. Eight blocks used ABBA for two variants and ABCCBA for
three. Each block divides generated tokens by the combined decode time
for each variant. Rates below are means of the block rates. Relative
changes are paired percentages against A with one standard error.

The short test used the first 256 tokens of a C source sample, 40 decode
steps and a 2,048-token context. Both widths followed the highest logit
at every step. The token sequence hashes agreed across variants.

| Candidates | Old tok/s | New tok/s | Paired change | Faster blocks |
| --- | ---: | ---: | ---: | ---: |
| 1 | 25.55 | 25.65 | +0.44% ± 1.00% | 5/8 |
| 20 | 23.50 | 25.06 | +6.58% ± 1.64% | 7/8 |

A separate run exercised `q4_sampler_pick` at each step with Nano chat
defaults (20 candidates, temperature 1, top-p 1, min-p 0.05, no penalty)
and seed 7654321. On a 256-token Italian prefix and 48 decode steps,
the mean rose from **20.18 to 21.72 tok/s** (+7.71% ± 1.82%, 8/8 blocks).
The sampled token hashes matched. This measures decode including sampling
and excludes prompt formatting, tool execution and terminal output.

The desktop had concurrent activity during the measurements. The original
standalone `--bench --bench-pp 512 --bench-tg 128 --bench-reps 8` averaged
256.16 tok/s for prefill and 23.77 for decode. A later run of the updated
binary averaged 204.10 and 19.56. These runs took place under different
loads. The paired results are more informative than these absolute rates.

The paired repeat kept the same synthetic 512-token input, 128 decode
steps and default 16,384-token model context. Each block rotated which
variant went first (ABCCBA, BCAACB, CABBAC). All 48 timed runs matched
the reference token IDs exactly, including the first prediction and the
prediction after step 128.

| Greedy decode, 512 + 128 | Mean tok/s | Paired change vs. A | Faster blocks |
| --- | ---: | ---: | ---: |
| A. Previous q4 | 18.43 | — | — |
| B. Updated q4 | 19.84 | +7.70% ± 0.54% | 8/8 |
| C. Direct DS4 GPU argmax | 20.15 | +9.34% ± 0.63% | 8/8 |

The updated bridge averaged 1.49% ± 0.54% below direct DS4 argmax.
C calls the DS4 decode API inside the same process, excluding the CLI
and output formatting. Prefill averaged 202.09 tok/s on A and 201.98
on B (−0.04% ± 0.37%). The short test did not establish a greedy gain.
The results apply to the particular prompts, contexts and system loads
tested here.

### Alternatives and correctness

In the short test the GPU-only path reached 25.72 tok/s with one candidate (+0.78% ± 1.57%
against A, 4/8 wins). It only returns an ID and leaves the previous host
logits in place. q4 must also return the winning score and support reading
the current row without advancing the session. The full-row interface
keeps host selection. Section 33 covers direct selection for ID-only calls.

Preliminary single DS4 CLI runs with and without MTP gave 21.66 and 24.15
tok/s on Italian text, 25.02 and 24.21 on C code. The greedy continuations
agreed. A separate two-token speculative probe used top-k 1 to obtain the
verification logits at each cycle boundary. All 80 Italian and 67 code
rows differed from ordinary decode, with maximum absolute errors of
1.23e-5 and 1.69e-5. The top IDs agreed. Nano MTP stays off by default.
Section 32 covers the subsequent optional integration.

The production binaries before and after the change produced identical
output and bit-identical float32 logits over 128 Italian and 160 code
completion steps, plus 96 sampled chat steps at temperature 0.8, top-k 20
and seed 7654321 (100,663,296 scores). Repeating the Italian completion
and the sampled chat without dumps reproduced both outputs. The two
greedy continuations also matched DS4 after stripping the q4 prompt echo
and DS4's final newline.

All seven `make test` suites passed with and without DS4. The selector
was checked against a complete sort, including ties, non-finite scores,
cutoff widths up to 64 and a full Nano vocabulary. The sampler suite
also passed with AddressSanitizer and UndefinedBehaviorSanitizer in the
Qwen-only build. With `Q4_TEST_MISTRAL` pointing to the model, reading
the current row with and without a logits buffer returned identical
candidate IDs and scores at widths 1, 20, 64 and 5 without advancing.

The Qwen4 comparison against llama.cpp passed `tools/compare.sh` using
the pre-change `src/qwen4.c` as corpus. This included vision, dense and
sparse 2,300-token prefixes, speculative rollback and prompt cache recovery.
Across four 512-token chunks the perplexity estimates were 2.7992 ± 0.1815
for q4 and 2.8044 ± 0.1824 for llama.cpp.

## 32. Native MTP on Mistral 5 Nano (2026-12-20)

The same MXFP4 file contains one next-token prediction layer and 27
`mtp.*` tensors. The optional `--mtp` path sets DS4's `glm_mtp` engine
option and uses `ds4_session_sample` followed by
`ds4_session_eval_speculative` at revision `dd23541`. DS4 predicts one
extra token, verifies the pair and restores the recurrent state after
the first token on rejection. q4 records exactly the returned IDs,
including a possible end token, and limits the cycle to one token at
the end of a generation budget or context. Both arms of the benchmark
share the model and have separate sessions.

### Measurements

The M2 Max ran eight ABBA blocks per prompt in `q4 --bench --mtp` with
a 2,048-token context and 256 prompt tokens. Each arm ran once for
warm-up outside the measurements. The table gives mean decode rates,
the mean paired change with one standard error, and the fraction of
drafts accepted. The code run used an odd output budget to exercise
the final single-token step. The benchmark checked the full generated
ID sequence against regular greedy decoding in every block.

| Input | Decode tokens | Regular tok/s | MTP tok/s | Paired change | Accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| C source | 49 | 20.63 | 22.76 | +10.36% ± 0.90% | 54.8% |
| Italian text | 48 | 21.27 | 17.34 | −18.40% ± 0.62% | 14.6% |

MTP won every code block and lost every Italian block. These short
samples do not establish a general performance difference between
languages or tasks. The option remains explicit.

### Numerical contract

Single-token decoding keeps q4's sampler and arithmetic. With MTP,
DS4 applies temperature and filtering using its own random stream,
including the tentative draw during verification. The verification
kernel processes two rows together and can round differently. The
observations in section 31 do not establish an error bound. No tolerance
is used to accept a change to the default path. The greedy Metal kernel
can return only the next ID, so a request for the previous host logits
is refused until a new full row is available. The CLI rejects
`--dump-steps`, nonzero presence penalties and batches below two with
Nano MTP.

For a 281-token code prompt and a 97-token continuation, q4 and the
DS4 CLI produced byte-identical continuations after removing the prompt
echo and trailing CLI newline. Both accepted 30 of 67 drafts in greedy
mode and 35 of 61 at temperature 0.8, top-k 20, top-p 0.95, min-p 0
and seed 35791.

The standard path reproduced the previous executable's full output
and 42,205,184 float32 scores byte for byte across 97 greedy code steps
and 64 sampled chat steps. Real-weight tests checked replay from a fixed
seed, the final context slot, invalid sessions, draft accounting and
the guard against stale host logits. In a separate interactive test,
regular and speculative chat produced identical output and consumed
56, 105 and 56 context slots on two consecutive turns followed by a
reset and a repeat of the first turn. A Nano agent run returned a
short answer. In a second run the agent called Quaerens once, received
the checked solution of `x^2 = 9` and answered in the next turn. The
trace contained one closing marker per turn.

All seven test suites passed in the dual-model and Qwen-only builds.
`Q4_TEST_MISTRAL_MTP=1` with `Q4_TEST_MISTRAL` pointing to the model
passed on Metal. The Qwen4 run of `tools/compare.sh` against llama.cpp
also passed, including vision, QSA, MTP state, CPU rollback and cache
recovery. The four-chunk perplexity estimates matched section 31.

## 33. Context copy and direct greedy decoding on Nano (2026-12-20)

Nano now uses the same suffix index, acceptance history and draft length
rule as Qwen4. The cost estimates in section 14 are still the Qwen4
estimates. Each pass starts with an ordinary model prediction and can
carry up to seven continuation tokens from earlier in the context. The
token budget, remaining context, batch width and end marker restrict the
pass. With sampling, q4 tries each proposal against the causal logit row
and only commits the random draw and presence bit on a match.

DS4 `dd23541` exposes the MTP predictor through its public API. Verifying
arbitrary IDs needs the internal Nano graph. The optional Makefile rule
compiles DS4 once in the `Q4_DS4_COPY_UNIT` branch of `src/qwen4.c`.
This keeps the local DS4 checkout untouched. Only Metal copy sessions
reserve extra output rows. Recheck this interface when upgrading DS4.

Two-row verification uses DS4's in-kernel snapshot after the first token.
For wider passes the bridge saves the recurrent GDP state and all three
convolution histories before evaluation. Attention entries beyond the
accepted position cease to be visible when the position is restored.
On rejection the bridge swaps the saved buffers back and replays the
accepted prefix once. Only verified tokens enter either token history.
Forced long guesses can cost more than ordinary decoding on a miss.

### Copy measurements

The M2 Max ran the same Nano MXFP4 model with Metal and
`--ctx 2048 --bench --copy --bench-pp 256 --bench-tg 65 --bench-reps 8`.
The benchmark allocated 768 tokens per session after rounding.
Each block used ABBA order with a separate warm-up for each arm.
Both arms consumed the same prompt and generated identical token IDs.
As with Qwen4, resets clear the suffix index and retain the acceptance
statistics. The table gives mean decode rates and the mean paired change
with one standard error.

| Input | Greedy tok/s | Copy tok/s | Paired change | Verified drafts per run |
| --- | ---: | ---: | ---: | ---: |
| Repeated C source | 23.37 | 60.35 | +158.26% ± 3.33% | 56 of 56 |
| Italian text | 21.78 | 21.86 | +0.35% ± 1.53% | 0 proposed |

The repeated input used a short source excerpt repeated three times
and truncated to 256 tokens. All eight blocks benefited. This workload
intentionally favors copying. On the Italian input the policy skipped
every proposal and the difference was within measurement noise. A
separate forced-width stress test on unrepeated source accepted just
17 of 151 proposals in 23 passes. It reproduced all 97 greedy tokens.
Keep adaptive selection for normal use.

### Direct greedy decoding

The CLI can use `ds4_session_eval_argmax` whenever generation only needs
the next ID. This is the ID-only interface considered in section 31,
now separate from the public full-row evaluation path. Requesting step
logits or applying a presence penalty still uses real scores. A greedy
GPU step cannot expose an obsolete host logit row.

An instrumented `q4 --bench` repeated the 512 + 128 comparison in
section 31 with a 16,384-token model context and a 1,024-token
benchmark session. One loaded engine ran the old
host selection path, the new q4 path and the direct DS4 argmax loop.
Each arm had a warm-up. Eight blocks rotated ABCCBA, BCAACB and
CABBAC. All 48 timed runs matched the reference 128-token sequence.

| Greedy path | Mean tok/s |
| --- | ---: |
| Previous q4 | 21.71 |
| Current q4 | 22.07 |
| Direct DS4 API | 21.32 |

Paired changes were +1.70% ± 1.44% versus the old path and +3.71% ± 2.14%
versus direct DS4, with one standard error. q4 won five of eight blocks
against each comparator. These results are consistent with parity. They
do not establish a speed advantage over DS4. The comparison excludes
model loading, terminal I/O and sampling with positive temperature.

### Correctness checks

The previous executable and the new one produced identical output and
101,449,728 bitwise identical float32 values with regular `--dump-steps`
on source code, repeated code, Italian text and sampled chat. Sampled
native MTP also matched its previous output.

Forced copy widths of one and seven accepted 10 of 30 and 17 of 151
proposals on the source prompt. Both reproduced the regular output and
all 97 next-token argmaxes. All 97 logit rows in each run differed
numerically from regular decoding. Maximum absolute differences were 5.103e-5 and
4.244e-5 respectively, rounded up. Very close scores can change the
selected token. A separate sampled run with presence penalty 0.2 and
seed 7654321 matched the regular output for 97 tokens.

The real-weight tests checked token history, context bounds, sampling
state and resets with adaptive and forced proposals. A three-turn chat
including `/reset` matched the previous output and context sizes. The
Quaerens agent made one tool call and obtained a checked certificate.
The seven unit suites passed with and without the DS4 backend.

The Qwen4 run of `tools/compare.sh` passed, including vision, QSA,
MTP state, CPU rollback and prompt cache recovery. On four 512-token
chunks of the previous `src/qwen4.c`, perplexity was 2.7992 ± 0.18151
for q4 and 2.8044 ± 0.18239 for llama.cpp.

## 34. Qwen4 Metal worker teams and independent processes

### Model, measurement and scope

Apple M2 Max, 96 GiB unified memory, native Metal, 2026-12-21. The main
checkpoint is Qwen4-35B-A3B-UD-Q4_K_M split into two GGUF shards of
23,664,328,800 and 11,520,258,240 bytes. The separate comparison with
DwarfStar uses the same Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf file on
both sides (65,350,746,112 bytes). Its dense matrices are BF16.
The two checkpoints have different arithmetic and traffic.

The prompt is the first 100,000 bytes of the pinned DwarfStar ds4.c
at dd23541a2df726dae82fbba1cbb4fb233a6e5f02. Its SHA-256 is
3ecb7499a60347482a92553a11bdb9c92c8f968571d0915420bef4f66950f1d0.
For the context sweep the longer source is the first 25,400 lines of the
same file, SHA-256
bfef8b209ceb6e6c4593551bb285a126542fc3e56c23f314a0a9d2fbabf5bea7.
A benchmark uses the specified token prefix. Each stream has a distinct
last input ID before timed greedy decode. All throughputs below are tokens
per elapsed second. Per-worker figures in synchronized trials divide the
total by the number of active workers. The coordinator is excluded.

Run the commands below from qwen4. The DwarfStar checkout is read-only.
No change to the OS, wired-memory limit or power settings is required.

```sh
M="$HOME/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf"
W="$HOME/models/ds4/Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf"
D=$(mktemp -d)
git -C "$HOME/Documents/ds4-original" show dd23541a2df726dae82fbba1cbb4fb233a6e5f02:ds4.c | head -n 25400 > "$D/source"
head -c 100000 "$D/source" > "$D/prompt"
shasum -a 256 "$D/source" "$D/prompt"
make && make test
Q4_TEST_QWEN="$M" ./build/test_sampler
sh tools/compare.sh "$M" "$D/prompt" 5
bench() { ./build/q4 -m "$M" -f "$D/prompt" --bench --batch 512 --bench-tg 24 --bench-reps 8 "$@"; }
bench --bench-pp 2048 --bench-batch 2048
bench --bench-pp 2304 --bench-prefix 2048
for w in 2 4; do
    Q4_TEAM_BATCH=0 bench --bench-pp 2048 --bench-streams "$w"
    Q4_TEAM_BATCH=1 bench --bench-pp 2049 --bench-streams "$w"
done
for k in 2048 8192 16384 32768 65536 131072; do
    /usr/bin/time -l ./build/q4 -m "$M" -f "$D/source" --bench --bench-pp "$k" --bench-extend 512 --bench-tg 24 --bench-reps 8
done
```

Compare within a run. Warm-up rounds are excluded. Paired comparisons
use eight ABBA blocks, two observations per arm per block. A percentage
is the ratio of the two arm medians minus one. The block check averages
the two samples of each arm within each block. This was an interactive
machine. Compiler jobs and other applications ran during parts of the
study, and the OS page cache was never purged. The estimates are local
observations under that load. They cannot establish an idle-system ceiling.

### Profile and shared work

Before these changes the native split model ran at a median 512.65
prefill and 49.84 decode with 2,048 input tokens, 32 generated, batch
512 and eight warm runs. A five-run profiling sweep over batches 512,
1,024 and 2,048 gave prefill medians of 513.92, 542.82 and 578.76.
The batch-512 profile covered 216 evaluations, 12,480 tokens and 37
graph builds. Host graph setup averaged 0.980 ms and inputs 0.262 ms
per evaluation against 125.469 ms in compute, including prefill.
The full graph used a single backend split. These are aggregate phase
times across prefill and decode.

The weight budget tool estimates 3.239 GB per token on the split model,
of which QKV and the output head account for 802.2 and 540.3 MB. A
single worker cannot reuse these matrices across consecutive tokens
without first predicting the next token. Separate histories allow
concurrent use without a guess. Routed experts can differ across
workers. The BF16 model has a 5.342 GB budget per token. This estimate
excludes KV, intermediate activations and the gathered embedding rows.
A local streaming microbenchmark observed 274–337 GB/s across four
sizes. Dividing by 3.239 GB gives a weight-only estimate of 85–104
tokens/s before all other reads, computation and scheduling. That
estimate does not apply to a group that shares matrix reads.

| Paired operation | Earlier | Later | Change |
|---|---:|---:|---:|
| 2,048-token prefill, batch 512 vs 2,048 | 425.50 | 486.30 | +14.29% |
| Same prefill to first candidate, ms | 4,813.23 | 4,211.38 | −12.50% |
| Following 24 tokens | 41.93 | 41.85 | −0.19% |
| 2,048 shared tokens, prefix only, ms | 4,598.23 | 9.37 | −99.80% |
| Next 256 input tokens, ms | 736.89 | 785.43 | +6.59% |
| Total to first candidate on a prefix hit, ms | 5,334.06 | 794.51 | −85.11% |
| Two workers, serialized vs private waits | 38.10 | 39.66 | +4.11% |
| Four workers, serialized vs private waits | 36.76 | 38.87 | +5.74% |

All eight blocks favored the larger prefill batch, the prefix hit and
the overlapping waits for both worker counts. Batch 512 remains the
general default because a change of chunk boundaries may affect rounding.
The prefix trace stores one snapshot per team and preserves the original
worker chunk boundary. Its benefit starts with the second matching
prefix. A miss computes the prefix and records a snapshot. Additional
host memory depends on the active cache rows and speculative state.

### Context sweep

One full prefill built each prefix. Eight repetitions restored that
state before timing the final 512 prompt tokens and the next 24 greedy
tokens. The results describe extension of an existing context. Full
prompt processing was outside the repeated measurement. The last two
columns are macOS maximum RSS and peak footprint from time -l in GiB.
RSS includes file-backed model pages.

| Context | Restore ms | Last 512 ms | Prefill | Decode | RSS | Footprint |
|---:|---:|---:|---:|---:|---:|---:|
| 2,048 | 12.09 | 1,245.28 | 411.16 | 43.76 | 24.67 | 2.32 |
| 8,192 | 14.60 | 1,341.30 | 381.72 | 40.30 | 25.37 | 2.59 |
| 16,384 | 18.82 | 1,255.41 | 407.84 | 43.02 | 26.10 | 2.96 |
| 32,768 | 16.65 | 1,272.14 | 402.48 | 50.32 | 27.56 | 3.69 |
| 65,536 | 35.18 | 1,276.00 | 401.25 | 49.57 | 30.52 | 5.16 |
| 131,072 | 79.06 | 1,400.82 | 365.50 | 45.18 | 34.60 | 8.08 |

### Independent instances before joint projections

Each process loads a model, creates private state, performs two warm-ups
and waits at a socket barrier. The parent measures earliest start to
latest finish and rejects incomplete histories. Eight measured rounds,
2,049 prompt tokens and 32 generated tokens per worker, batch 512.
For a mixed pair the second process uses the BF16 routed file and
`--ple-warm off` applies to both. The paired socket protocol measures
steady decode and excludes loading and prompt processing.

| Processes | Workers each | Model | Total | Mean per worker |
|---:|---:|---|---:|---:|
| 1 | 1 | Split | 37.58 | 37.58 |
| 1 | 2 | Split | 41.81 | 20.90 |
| 2 | 1 | Split | 41.95 | 20.98 |
| 2 | 2 | Split | 40.96 | 10.24 |
| 3 | 1 | Split | 39.46 | 13.15 |
| 2 | 1 | Mixed | 33.30 | 16.65 |

Four independent split instances failed during prefill with
`kIOGPUCommandBufferCallbackErrorOutOfMemory`. Zero timed rounds
completed. System pressure stayed at level 1 in the samples, and the
swap-out counter stayed at 2,257,591. The sampled maximum system-wide
wired memory for the runs including the mixed pair was about 56 GiB.
A process RSS around 25,254 MiB includes shared file-backed pages. Adding
RSS across processes double counts those pages. Normal VM pressure alone
cannot predict whether Metal can admit another command buffer.

### Matched DwarfStar comparison

The optional driver is built with `make routed` in this tree.
Both tokenizers produced the same 38,264 input IDs on the prompt.
Use the routed BF16 checkpoint for both sides, batch 2,048, no full
PLE warm-up, 2,048 shared prompt tokens and 24 timed decode steps.
The multi-worker path consumes one further distinct token before timing.
The optional driver uses `DS4_BENCH_MATCH_Q4=1`. The two four-run sets
per engine were ordered Q4, DwarfStar, DwarfStar, Q4. The separate Q4
stream comparison used eight ABBA blocks.

| Engine and path | Prefill | One | Two total | Four total |
|---|---:|---:|---:|---:|
| Native Q4 with private waits | 553.44 | 37.04 | 28.88 | 30.67 |
| DwarfStar, routed | 456.90 | 32.39 | 42.03 | 55.35 |

The cross-engine comparison checks input identity. Differences in
reduction order and routing remain possible. No cross-engine logit
equivalence is claimed. The split Q4 figures cannot establish a win
against DwarfStar on this different file.

### Rejected and conditional paths

- The IQ4_XS simd shuffle experiment took 64.3–70.8 microseconds per
  chained expert operation against 29.3–30.4 for the original controls.
  Alternative Q4_K shapes had overlapping results and no established
  end-to-end benefit. The original kernels remain.
- The initial grouped graph interleaved all candidate fusion spans.
  Greedy IDs could agree even with a maximum absolute logit difference
  above 0.001. The discrepancy disappeared with fusions disabled.
  That plan was discarded. The replacement aligns individual dense
  vector projections and preserves the intervening operations.
- Existing speculative paths on a 128-token prompt and 96 generated
  tokens gave mean gains of 6.94% ± 0.58 percentage points for MTP and
  4.01% ± 1.99 for copy over eight paired blocks. Draft acceptance was
  75–78.4% and 66.7% respectively. One copy block slowed by 3.65%.
  Both remain explicit options. Enabling one changes the verification
  schedule and may change rounding.

### Native grouped projections

The team holds the lock for preparation and readback. A worker ready to
submit one token waits up to 1 ms for available peers. Up to four
independent sessions then use one graph with existing buffers and a
single event before their private layer-zero passes. Each session keeps
its own token history, recurrent state, attention and indexer cache,
sampling and tool state. The join uses a single Metal backend split.
Ineligible steps continue through the scheduler. A failure after GPU
submission fails the group to avoid replaying a recurrent update.

The planner follows weight identity and preserves the allocation order
of every session's operations. It builds use counts for GGML fusions.
A graph revision invalidates stale pointers even if allocation reused
an address. Metal patch 0015 shares Q8_0 or BF16 matrix reads across
two or four separate vectors with the original lane assignment.
Three adjacent projections use one pair and one ordinary mat-vec.
Each group still dispatches attention, expert selection and routed
expert operations separately. The Metal switch for a shared graph
with individual projection kernels is `GGML_METAL_NO_TEAM_MV=1`.
`Q4_TEAM_BATCH=0` keeps the event scheduler without grouping.

| Input | Active workers | Private events | Grouped | Mean per worker | Change | Blocks faster |
|---:|---:|---:|---:|---:|---:|---:|
| 257 | 2 | 40.61 | 52.55 | 26.27 | +29.40% | 5/5 |
| 257 | 4 | 39.14 | 62.23 | 15.56 | +58.99% | 5/5 |
| 2,049 | 2 | 36.91 | 48.31 | 24.15 | +30.86% | 8/8 |
| 2,049 | 4 | 40.25 | 60.56 | 15.14 | +50.46% | 8/8 |

The 257-token rows are preliminary screens. The 2,049-token runs used
24 greedy steps per worker and the source prompt, with the branch ID
chosen just before timed decode. The paired mean gains were 30.17% ±
1.23 and 50.58% ± 0.54 percentage points (standard error across eight
blocks). Process RSS peaked at 24.90 and 25.28 GiB. Including untimed
checks, two workers submitted 432 pairs. Four workers submitted 395
groups of four, 34 of three, 21 pairs and four ungrouped steps.
The earlier serialized-vs-events measurements used 2,048 input tokens,
so their deltas should not be multiplied into these figures.
The measured candidate kept two cached graph plans. The final cache
retains four combinations to accommodate out-of-phase workers.
Its size has no separate speed claim.

### Fresh process and steady-state timing

Five process starts of each binary used a 40-token deterministic completion
with the same prompt and output. Time to the first byte following the
echoed prompt included startup and model loading. Repeating the same
binary immediately gave 1.340–1.355 s across four observations.
Changing binaries gave 7.471–7.861 s across five observations.
The first observation was 2.583 s. This run compared the initial
executable with the prefix and event implementation. The order effect
dominates those data, so no change in cold-start performance is claimed.
A fresh process can still use the OS page cache. The GPU and filesystem
caches were never flushed.

```sh
bench --bench-pp 2049 --bench-tg 2048 --bench-window 256 --bench-reps 5
bench --bench-pp 2049 --bench-tg 1024 --bench-window 128 --bench-streams 2 --bench-reps 5
```

The timing windows cover consecutive token evaluations on the same
state. Only the complete trajectory resets between repetitions. Two
short warm-ups compare 32 full logit rows before timing. Timed repetitions compare all greedy input IDs.
The single-stream results include concurrent compilation work on the
computer. The measurements alone cannot identify thermal throttling.

| Active workers | Tokens per worker | Window per worker | Full-run median | Mean per worker | First window | Last window | Change |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2,048 | 256 | 34.37 | 34.37 | 34.58 | 34.05 | −1.53% |
| 2 | 1,024 | 128 | 47.94 | 23.97 | 48.37 | 48.15 | −0.46% |

The full-run rate divides total tokens by total wall time before taking
the median over five repetitions. First and last columns are the
medians for the corresponding window. The five individual rates for a
single stream were 37.27, 34.07, 33.95, 34.37 and 35.10. Multiple
compiler processes were active during this series, including a rebuild
during the last repetition. Paired first-to-last changes ranged from
−8.9% to +3.2%. The two-worker totals were 48.32, 47.78, 47.94, 48.22
and 47.94 with first-to-last changes of −2.1%, +1.2%, −1.1%, +1.4%
and −0.8%. The scheduler submitted 5,152 pairs including the grouped
warm-up. Timed RSS ranges were 25,267–25,290 MiB and 25,587–25,613 MiB.
The corresponding peak memory footprints were 2.32 and 2.62 GiB.
System pressure stayed at level 1 in the samples and swap-outs did
not increase. No thermal warning was reported by pmset at the checks.
These observations do not establish temperature, clock frequency or
the cause of any individual slowdown. This sweep ends near 4K and 3K
tokens respectively. The 128K extension experiment above is separate.

### Production paths and regression coverage

A matched run of the real agent used one coordinator and two fresh
workers with `--agents 3 --no-web --effort off --ctx 16384 --temp 0
--max-steps 5`. It delegated two independent writing tasks and collected
their results. The first worker missed the shared prefix and the second
hit it. The final stdout, coordinator trace and both worker traces matched
the serialized reference byte for byte. The 390 tokens generated during
the common interval took 10.921 s serialized, 9.648 s with private events
and 8.147 s with joint submission. The last run measured 23.94 tokens/s
per worker and 47.87 combined. The full 552-token task took 40.558,
35.549 and 33.755 s respectively, including coordination. These are
individual functional runs, separate from the replicated decode trials.

With 32 tokens per worker at 2,049 input tokens, the production
`--bench-instances` harness gave 56.45 total (14.11 mean) for one
instance with four workers, and 50.81 total (12.70 mean) for two
independent instances with two workers each. Both values are medians
over eight rounds. Independent processes can share mapped pages but
cannot group projections across backends. The earlier ungrouped
two-by-two observation was 40.96. These process trials were separate
in time, without an interleaved speed claim.

One earlier `--bench-streams --copy` comparison failed. A normal
session reset keeps the adaptive copy statistics. That let the second
arm choose different drafts on an identical history. The benchmark now
resets only its own policy to the same initial conditions before each
arm. Interactive copy behavior is unchanged. With the verified policy
reset and the same 256-token input, two streams and 32 generated
tokens each, eight ABBA blocks gave 36.82 vs 46.57 total (+26.48%),
18.41 vs 23.28 per worker. All eight blocks favored the grouped path.
There were 468 pairs and 90 individual rendezvous including warm-ups.

The seven test suites passed, including agent tools, sampler, image
resampling, chat attachments and copy. The real Q4 sampler test checked
four modes of prefix restore, invalid sizes, changed token IDs and
branch isolation. It compared all 248,320 logits at 12 consecutive
steps in each of four distinct histories against individual evaluation,
with staggered boundaries, group sizes 1–4, 16 candidates and deliberate
departures from the predicted token. The Metal log confirmed dispatch
of both widths with Q8_0 and BF16 weights. These are numerical checks
on the tested histories. They do not prove equivalence on all inputs.

The final four-worker test of the routed BF16 file used
`Q4_TEAM_BATCH=1`, `--ple-warm off`, batch 2,048 and the same 2,049
prompt and 24 generated tokens. Private events and grouped projections
measured 27.36 and 45.89 total (6.84 and 11.47 per worker, +67.71%,
all eight blocks faster). DwarfStar's earlier 55.35 remains higher on
that checkpoint. The Q4 policy for this format stays opt-in. The
optional routed build passed `make routed-test`, including the agent,
n-gram, kernel and expert specialization checks. Its negative loader
checks intentionally reject an unaligned file and the wrong n-gram type.

The [individual records](m2-max-q4-runs.csv) give the ABBA position,
worker count and input size. A is the earlier path and B the candidate.
Extension uses E and excludes restoration from TTFT. The continuous
rows give the number of tokens in the window and the cumulative endpoint.
The independent rows measure synchronized process wall time. Empty
cells indicate fields outside that measurement. The shorter screens,
experiments, independent runs and eight-block comparisons are distinct.

### Optional one-vector reduction

The ordinary two-row mat-vec reduction initializes a 32-lane shared
row with zeros, synchronizes, writes the active simdgroup sums and
synchronizes again. Patch 0016 specializes the same one-barrier
reduction as the shared kernel for one vector. Each simdgroup writes
its own sum. After the barrier, the first simdgroup loads those sums
and supplies zero in unused lanes. Products, lane assignment and
the two simd_sum operations follow the original Q8_0 and BF16 kernels.
This applies only to compatible contiguous and aligned inputs with
four simdgroups. Set `GGML_METAL_SOLO_MV=1` before launch. The broader
kernel family and the automatic multi-worker policy remain separate.

The development benchmark used a one-worker version of the ABBA stream
comparison. It switched the kernel inside the process before each arm,
restored all but the last input token, and ran all greedy steps of a
trajectory without resetting. The release selector reads the environment
once, so reproduce each setting in its own process. Eight measured ABBA
blocks for each input length gave the following results.

| Input | Decode steps | Original | One barrier | Median change | Mean paired change ± SE | Blocks faster |
|---:|---:|---:|---:|---:|---:|---:|
| 2,049 | 32 | 35.46 | 36.55 | +3.07% | +3.10% ± 1.25 pp | 5/8 |
| 8,193 | 128 | 34.70 | 35.76 | +3.04% | +2.77% ± 0.88 pp | 7/8 |

The smaller effect and the losses in individual blocks argue for an
explicit option. The released kernel passed the real-weight sampler
tests and produced byte-identical text and float32 rows relative to the
initial executable for 40 steps in each of regular, forced QSA, copy
and MTP modes. Each comparison kept the mode fixed. These four comparisons
covered 39,731,200 float32 values on the same deterministic prompt.

```sh
GGML_METAL_SOLO_MV=1 ./build/q4 -m "$M" -f "$D/prompt" --bench --batch 512 --bench-pp 2049 --bench-tg 2048 --bench-window 256 --bench-reps 5
```

With the shipped selector enabled, five uninterrupted runs on the split
model averaged 41.03, 40.94, 41.40, 41.58 and 41.84 tokens/s over
2,048 generated tokens apiece. The median full-run rate was **41.40**.
The median rates in consecutive 256-token windows were 41.94, 41.06,
41.18, 41.47, 41.45, 41.33, 41.28 and 40.91. Every last window was
slower than its first by 0.8–4.0%. The ratio of the two window medians
gives a 2.45% decline. The intermediate windows and later repetitions
recovered speed. A small end-of-context cost remains. RSS stayed within
25,258–25,277 MiB during the windows. The process peaked at 24.69 GiB
RSS and 2.31 GiB footprint. The background workload changed from the
earlier 34.37 run. Use the paired 3% estimates above for the effect of
the kernel. This observation alone cannot isolate elapsed time from
growth of the active context.

### Independent reference and limits

The final default build passed `tools/compare.sh` against the local
llama.cpp oracle. Token IDs matched on all six inputs. With Metal fusions
disabled, the last-token rows matched bit for bit for individual tokens,
the 322-token dense batch, pool mask reuse, repeated PLE inputs at chunk
sizes 8 and 293, and all three 2,300-token context checks (dense to sparse,
forced sparse and sparse with MTP state). Vision layout, embeddings and
logits matched. Five 512-token chunks evaluated 1,275 tokens. Q4
perplexity was 3.0423 ± 0.18652 against 3.0445 ± 0.18659 for llama.cpp.
The greedy and sampled ahead-vs-no-ahead checks passed with and without
forced QSA. CPU speculative rollback, a cache hit and recovery of a
truncated MTP snapshot matched. These regression checks leave broader reasoning and
tool-use quality unmeasured.

The single-process Metal result is limited by the operations that
remain private, in particular recurrent updates, QSA selection and
attention, and reads of different experts. A larger group would need
a new occupancy and bandwidth study. No change was made to model
quantization, the number of selected experts, KV precision, context
limits, macOS settings or thermal protections. There is no estimate
of the absolute performance ceiling from these trials.
