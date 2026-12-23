# q4

q4 runs Qwen4-35B-A3B and Mistral 5 Nano locally. Both can use Quaerens in conversation.
You can describe a math problem in plain language. The agent translates it into
formal LaTeX and asks Quaerens to prove a claim, find a counterexample, or solve an equation.
It can also check a program against its specification using Quaerens CS.
The agent shows the verdict from Quaerens alongside its own explanation.

## Use

From the repository root, build q4 and Quaerens, then start a conversation with your GGUF model.
For a split model, pass the path to the first shard. The default build
also updates the bundled engine, checker and notation guide when the
Quaerens sources are present in the parent checkout. To refresh just
these files, use `make quaerens`.

```sh
cd qwen4
make
./build/q4 -m /path/to/model.gguf --quaerens --effort low --temp 0
```

`--quaerens` offers only the local solver. The verdict table shows the
statements the agent submitted and the certificate status for each one. Check
that the displayed statement matches the question. A response without a
verdict carries no new validation by Quaerens.

Use `--agent` for the coding workspace with file and shell tools.
Add `--agents 4` to give the coordinator up to three workers sharing one
loaded model and working directory. Each worker gets its own context on
first use. See [Agent teams](docs/AGENT.md#agent-teams) for delegation,
memory use and terminal controls.

```sh
./build/q4 -m /path/to/model.gguf --agent --agents 4 --ctx 16384 --cwd /path/to/project
```

### Qwen4 on M2 Max

For the split UD-Q4_K_M model, four decoding workers share dense Metal
projections automatically. The agent count includes the coordinator.
Two workers give a higher rate per answer. Four gave a higher combined
rate in the [M2 Max measurements](docs/OPTIMIZATIONS.md#34-qwen4-metal-worker-teams-and-independent-processes).
Actual concurrency depends on which tasks are ready. Each worker
retains a private context.

```sh
M="$HOME/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf"
./build/q4 -m "$M" --agents 5 --ctx 16384 --batch 2048 --cwd "$PWD"
GGML_METAL_SOLO_MV=1 ./build/q4 -m "$M" --chat --ctx 16384 --batch 2048
```

The second command tries the optional one-vector kernel. Omit the
variable to use the standard reduction. Both examples select a larger
prefill batch for throughput. Keep the same batch size for exact
comparisons. The normal default is 512. See [the recorded trials](docs/m2-max-q4-runs.csv).

### Comparing independent Qwen4 instances on Metal

Use `--bench-instances` to launch independent q4 processes. The coordinator
does not load weights. Each process owns a Metal backend and a team of
`--bench-streams` active decoding workers (one by default). For example,
these commands run two workers on one model, two independent instances
with one worker each, and two instances with two workers each. The model
path is the first shard of the split Q4.

```sh
M="$HOME/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf"
./build/q4 -m "$M" --bench --bench-instances 1 --bench-streams 2 --bench-pp 2049 --bench-tg 32 --bench-reps 8
./build/q4 -m "$M" --bench --bench-instances 2 --bench-pp 2049 --bench-tg 32 --bench-reps 8
./build/q4 -m "$M" --bench --bench-instances 2 --bench-streams 2 --bench-pp 2049 --bench-tg 32 --bench-reps 8
```

Add `-f TEXT` for a fixed text. Without a file q4 uses deterministic input IDs.
Add `--bench-peer SECOND.gguf` to use a different Qwen4 checkpoint in even
processes. Keep both vocabularies and the input compatible. Each worker
gets a distinct final prompt ID. The benchmark includes greedy selection,
model evaluation, thread scheduling and readback. The parent starts each
round after every process has finished prefill. It counts all generated
tokens from the earliest worker process start until the latest completion,
then lets the processes prepare their next round. The per-process columns
use each process's own interval. RSS includes file-backed pages, so adding
the RSS columns can count shared pages multiple times. An incomplete
round or changed greedy history fails the benchmark.

The benchmark drives the same worker threads as the coding agent. It
does not run external tools, create persistent conversations or start
servers. For real tasks, start a separate `./build/q4 -m "$M" --agents 3
--cwd DIR` in each terminal, using a distinct working directory for each
project. Each such team has one coordinator and up to two workers.

Other comparison modes use one process. Choose one mode with `--bench`.

| Option | Meaning |
|---|---|
| `--bench-streams N` alone | ABBA, private events vs shared projections on a supported M2 Max, otherwise serialized vs overlapping waits |
| `--bench-window N` | Continuous generation, reporting every N tokens per worker on average, with `--bench-streams` optional |
| `--bench-prefix N` | ABBA, recompute or restore N identical text tokens before the suffix |
| `--bench-extend N` | restore the prefix outside the timer, then measure the last N prompt tokens |
| `--bench-batch N` | ABBA, compare the requested batch size with N on identical input |

The prefix and batch comparisons check full-vocabulary logits before
timing and greedy token IDs throughout. The stream comparison checks
every logit row for up to 32 steps, or the first 31 and the last for
longer runs, plus the greedy IDs of every worker on every pass.
The window mode uses two short warm-ups of up to 32 tokens, compares
all their logits, and checks each full history against the first timed run.
Each window measures elapsed wall time across all workers. The last window
may be shorter. RSS includes mapped weights. No context is reset at a
window boundary. Use `--bench-reps` to repeat the whole trajectory.

```sh
./build/q4 -m "$M" --bench --bench-pp 2049 --bench-tg 2048 --bench-window 256 --bench-reps 5
./build/q4 -m "$M" --bench --bench-pp 2049 --bench-streams 2 --bench-tg 1024 --bench-window 128 --bench-reps 5
```

See [measurements](docs/OPTIMIZATIONS.md#34-qwen4-metal-worker-teams-and-independent-processes)
and the [optional DwarfStar build](third_party/dwarfstar/README.md).

## Choosing a model

Each invocation loads one model. q4 reads `general.architecture` from the
GGUF. Qwen4 (`qwen4exp`) uses the existing GGML engine. Mistral 5
(`mistral5`, variant `nano`) uses the local DS4 C API in the same process,
including its Tekken tokenizer, hybrid attention, session state and embedded
vision encoder. A new build enables the optional backend only with an explicit
`DS4_DIR`. The Makefile records the selection in `build/model-config`
for later builds. From `qwen4/`, set the path to your checkout and run

```sh
export DS4_DIR=/absolute/path/to/ds4
make
./build/q4 -m "$DS4_DIR/gguf/NemoChonk-Nano-95B-A7B-Preview-Q8_0-MXFP4.gguf" --chat
```

The tested DS4 revision is `dd23541`. Keep `build/metal/` alongside the
executable. Use `make DS4_DIR=` for a Qwen-only build. No model is downloaded.
The Quaerens engine and checker build independently of both backends.

Use `--chat`, `--agent`, `--quaerens` and `--image` with either model.
Nano accepts one GGUF with [embedded vision](docs/VISION.md#mistral-5-nano).
Chat and agent mode use q4's top-k sampler with 20 candidates by default.
Nano starts at temperature 1, top-p 1 and min-p 0.05, with no presence
penalty. Use `--temp 0` for greedy decoding. Qwen-specific attention overrides,
PLE, external projectors, prompt cache files, training and
adapters require Qwen. The training chapters below apply to Qwen only.

`--bench` measures greedy decoding with one candidate. For Nano, see the
[paired measurements](docs/OPTIMIZATIONS.md#31-mistral-5-nano-candidate-selection-2026-12-20)
for both greedy decoding and the default 20-candidate chat sampler.

### Context copy on Mistral 5 Nano

Use `--copy` for repeated text, quotations or edits that preserve much of
the input. Nano looks up a matching suffix in the conversation and can
propose up to seven more tokens. Metal verifies the block against the
model. Only consecutive matches enter the session. A miss after several
matches can require evaluating the accepted prefix again.

```sh
model="$DS4_DIR/gguf/NemoChonk-Nano-95B-A7B-Preview-Q8_0-MXFP4.gguf"
./build/q4 -m "$model" --chat --copy --temp 0
./build/q4 -m "$model" --copy --bench --bench-pp 256 --bench-tg 65 --bench-reps 8 -f prompt.txt
```

Nano copy decoding requires Metal and a batch size of at least two. It
works with completion, chat, the agent and Quaerens. It uses q4 sampling,
including presence penalties, and supports `--dump-steps`. A rejected
proposal leaves the random stream unchanged. Batched evaluation may round
differently from single-token evaluation. The benchmark checks the
generated token IDs before reporting speed. Use either `--copy` or `--mtp`
in one run. Both are off by default. See the [Nano copy measurements](docs/OPTIMIZATIONS.md#33-context-copy-and-direct-greedy-decoding-on-nano-2026-12-20).

### Native MTP on Mistral 5 Nano

The MXFP4 model above includes a next-token predictor. Add `--mtp` to
enable it for completion, chat, the agent or Quaerens. The default stays
single-token decoding. No separate draft model is required.

```sh
model="$DS4_DIR/gguf/NemoChonk-Nano-95B-A7B-Preview-Q8_0-MXFP4.gguf"
./build/q4 -m "$model" --chat --mtp
./build/q4 -m "$model" --bench --mtp --bench-pp 256 --bench-tg 49 --bench-reps 8 -f src/qwen4.c
```

DS4 proposes one additional token and checks the pair against Nano.
At most two verified tokens enter the conversation per cycle. The
benchmark compares regular and speculative greedy decoding and checks
that both arms generated the same token IDs. Speed depends on how often
the model accepts the draft. See the [Nano MTP results](docs/OPTIMIZATIONS.md#32-native-mtp-on-mistral-5-nano-2026-12-20).

With `--mtp`, Nano uses DS4's sampling order and random stream for both
the first draw and draft verification. A fixed seed can produce a
different sampled answer from regular q4. Two-token GPU batches can
also round differently, even in greedy mode. Nano MTP requires a batch
size of at least two and zero presence penalty. Omit `--mtp` for
`--dump-steps`, which needs a complete logit row for every token.
The agent still uses regular decoding for filtered summaries.

To exercise the Nano decoding paths with the actual weights, run
`Q4_TEST_MISTRAL="$model" Q4_TEST_MISTRAL_MTP=1 Q4_TEST_MISTRAL_COPY=1 ./build/test_sampler`
after `make test`.

The runtime accepts absolute executable paths in `Q4_BASH` and
`Q4_OSASCRIPT` for the agent shell and the macOS clipboard helper.
An absolute `TMPDIR` selects the parent of temporary working files.

## Offline Mobbin references

In `--agent`, set `Q4_MOBBIN_SERVER` to an absolute path to the local
[Mobbin MCP server](docs/AGENT.md#design) or `Q4_MOBBIN_HOME` to the
checkout containing `mcp/server.mjs`. The server setting takes precedence.
With neither set, q4 still checks `~/Documents/mobbin/mcp/server.mjs`.
Set `Q4_MOBBIN_NODE` to an absolute Node executable or use an absolute
directory in `PATH`. Its read-only catalog works with
`--no-web`. For example, ask the agent to compare two onboarding flows in
the local Mobbin catalog. It can inspect screenshots when vision is enabled.
Set `Q4_MOBBIN_SERVER=off` to disable discovery. The browser checks for your
own pages remain independent of the catalog.

## Fine-tuning the first Quaerens call

The local trainer fits a rank-eight adapter on Qwen4's final output
projection. The GGUF stays read-only. Training and inference share the
Quaerens system prompt, tool schema, tokenizer and chat template.

```sh
./build/q4 -m /path/to/model.gguf --sft train.tsv --valid dev.tsv \
  --epochs 12 --save-adapter run.q4a
./build/q4 -m /path/to/model.gguf --quaerens --adapter run.q4a --temp 0
```

Each UTF-8 data file contains one example per line without a header. Use
tabs between a prompt, a mode (`explain`, `decide`, `program` or `text`)
and the target. For tool modes the target is one formal statement with
literal backslashes. For `text` the target is the assistant's response.
Keep the user's spelling, informal notation and incomplete questions.
Keep prompts distinct across splits.

The prompt can be a single user message or a conversation. For conversations,
start with `@dialogue`, include at least one pair of prior user and assistant
messages, then put `@user` before the current message. Separate all fields
with tabs. Here is an unlabelled prompt for review.

```text
@dialogue	mi calcoli l'integrale definito di 7x?	Tra quali estremi?	@user	da tre a meno due
```

For supervision, append the mode and target after the last user message.
Only the final assistant reply contributes to the loss. To include a prior
solver result, insert three fields immediately before the historical
assistant text. Use `@solve`, a mode (`explain`, `decide` or `program`) and
the statement the assistant previously submitted. The trainer reruns the
statement locally and requires one established result. It generates the
tool response and its claim ID, starting at Q1 for each history. If the
assistant corrected an earlier call during that exchange, put `@failed`,
the mode and the rejected statement immediately before `@solve`. Repeat
those three fields for each rejected attempt in chronological order.
Every attempt must actually return `UNSUPPORTED` and the final `@solve`
must establish a result. Each call consumes a claim ID. These markers
describe completed turns. The current turn uses the separate `@retry`
format for answer training. Plain exchanges and tool exchanges can
alternate. Only supply historical assistant text you have checked yourself.
The trainer rejects blank fields, incomplete pairs and labelled rows in the
unlabelled input.

This syntax is available to SFT and reviewed reinforcement training in all
three phases. The first rollout in each group shows each prior tool response
as a JSON-quoted `HISTORY_RECORD` before any current `TOOL_RECORD`. The current
statement and verdict, when present, use the next claim ID. Keep the final
user request out of the historical statements and answers.

Check target statements with the intended solver and checker before training.
The trainer checks the serialization of calls. It cannot tell whether a
formula faithfully expresses the user's question.

By default only assistant tokens through the end of the first reply contribute to
the loss. Both factors are fitted with Adam. Only vocabulary rows seen
in training targets can receive a correction. The full softmax includes
the combined probability mass of all frozen rows. The prefix cache is
shared across examples, and the hidden states and selected logits are
retained in memory until training finishes.

For repeated runs on the same local build, add `--sft-cache FILE`. The
first run writes the frozen hidden states, labels and logits to a private
local file before optimization. A second run can start from different
adapter weights if the active vocabulary rows and their order match.
The trainer checks the model fingerprint, tokenized examples, splits,
attention settings and payload checksum before reuse. An incompatible
or damaged cache stops the run. Use a fresh path after changing the
backend or build. Treat the cache as private training data. The cache
is optional and never needed for inference or reinforcement sampling.

For live collection with `--sft` and `--rejected`, the experimental
`--sft-share-prompts` option keeps one extra prompt snapshot in host
memory. It groups each preferred answer with its alternatives only when
their full tokenized histories match, including any tool results. The
snapshot ends just before the last prompt token. Each answer starts by
evaluating that token again from the same recurrent and attention state.
The trainer writes features at their original offsets and retains the
same train and validation splits, optimizer order and cache key. The
option does nothing on a cache hit and is unavailable in read-only
replay. Default collection still evaluates each example separately.

For a read-only comparison, use `--sft-replay` with `--sft-cache FILE`
and omit `--save-adapter`. Supply the original model and the same dataset,
phase, initial active rows, context and attention options. Use `--cpu` for
features collected on CPU. The model loader maps the GGUF shards for the
tokenizer and fingerprint. Replay reruns the local evidence calls and checks
the feature key and payload before running the optimizer on the CPU. It
does not create an inference session or write weights. A missing or
incompatible cache stops the run. The reported weight checksum can be
compared with the sixth 64-bit field of an exported adapter. Epoch zero can
win if no update lowers validation loss. A regular SFT run still needs to
export the selected checkpoint and verify the actual inference logits.

Add `--sft-report` to a replay to write a tab-separated validation report
to standard output. It includes a header and two blocks, `initial` and
`selected`, in the order of the positive validation file. The columns
give the stage, epoch, one-based row, expected action, predicted opening,
tool logit gap, target length, highest-score token matches, first mismatch
and mean token loss. The first mismatch is one-based and zero means all
targets match. Tied targets count as matches. Opening ties are reported
separately. When the tool token has no active row, its individual score
is unavailable and the report gives `unknown` and `NA`. The two blocks
can coincide when epoch zero wins. No message text is exported.

Use the row number to inspect both the prompt and the expected response.
Every position after the opening uses the reference prefix. A token
mismatch can reflect a different valid wording or a different equation.
Check generated replies in the chat before drawing conclusions about
their meaning.

To continue SFT, add `--init-adapter previous.q4a`. This preserves previously
active rows, adds new target rows and starts fresh Adam moments. The Adam
learning rate defaults to 0.0006 on a warm start and 0.002 on a cold start.
Use `--sft-rate R` to test a different positive rate on the same features.
By default the trainer saves the epoch with the lowest validation loss
if it improves on the starting projection. Choose a new output filename
for each run. After
writing, q4 reloads the file and compares the inference graph with the
reference projection on the first validation prompt. The file records a
checksum, dimensions and a fingerprint of the prompt and sampled GGUF
bytes. Use the same model shards at inference.

With `--select-route`, checkpoint selection also uses the first action on
each positive validation example. Both calls and text replies must appear
in validation and the tool token must have an active row. A candidate
must improve validation loss per token over epoch zero and retain at
least the initial number of correct openings in each class. Eligible
epochs are ranked by `balanced_opening`, the mean of the call and text
success rates. A tie between a call and text counts as a miss. Equal
scores favor lower token loss, then the earlier epoch. The flag works
with live SFT and read-only replay. It leaves optimizer steps unchanged.
This comparison measures just the first action on supplied histories.
Review the actual arguments and final replies on separate prompts.

By default each supervised token contributes equally. With
`--turn-balance 1` each positive reply contributes equally, so that a
short clarification or a rounded number receives the same total weight
as a long derivation. A value between zero and one interpolates between
the two objectives. For N positive target tokens across M replies, balance
B gives each token of a reply of length L the weight (1 − B) + B N/(M L).
The length includes the end token. The training log also reports
`turn_nll`, the mean of the per-reply average token losses. Checkpoint
selection defaults to validation loss per token. This option leaves the
preference terms, reinforcement updates and inference unchanged.

The training log reports token loss, token matches (`top1`), first-token
matches (`first`) and replies whose target is a highest-scoring token
at every position (`whole`). These are teacher-forced measurements.
When the tool opener is an active row, `opened` counts expected calls
that begin with the tool token and `unwanted` counts text prompts that
would open a call. A tie between that token and its strongest competitor
is counted separately in `ties`. None of these metrics judges the
meaning of generated arguments.

When the tool opener is active, `call_gap` and `text_gap` report its
mean logit minus that of the strongest other token on expected calls
and text responses respectively. A positive gap favors a call in both
groups. The two `*_bce` fields measure binary cross-entropy against the
target action, using the probability mass of every other token including
frozen rows. Groups with no observations are omitted.

The optional `--route-weight W` adds this binary loss at the first
token of each positive training reply. Each contribution has weight
`W * training_tokens / training_replies`, independent of reply length.
Use a training set with both calls and text when enabling it. The default
zero keeps the original optimization path.

With positive `--route-weight`, `--route-balance B` interpolates from
equal weight per reply (default 0) to equal total weight per action (1).
For a class of `C` replies out of `M`, the multiplier is
`(1 - B) + B * M / (2 * C)`. Only positive training rows count toward
these totals. The sum of the binary weights stays fixed. Checkpoint
selection defaults to per-token validation loss. Neither option changes
the decision rule at inference.

An optional `--rejected rejected.tsv` during continued SFT adds a direct
preference objective. For each prompt with reviewed alternatives, supply
one row per distinct rejected reply in the same format as the training file.
Keep a single preferred reply in the positive file. Match the entire
prompt including its history exactly. The trainer rejects unknown prompts,
duplicate pairs and identical replies. It compares the log probabilities
of both complete replies under the current projection and the starting
adapter. Within each prompt the trainer averages over its rejected replies.
Each prompt with alternatives contributes the same total weight, and all
its alternatives use the same optimizer step. The preference loss uses
beta 0.1 and an adjustable weight relative
to token supervision. `--preference-weight` defaults to 0.1. Compare with
`--preference-weight 0` from the same starting adapter and cache. The zero
weight keeps the negative examples, gradient computations and update order
in the run while removing their contribution to the parameter changes.

For closely matched pairs, `--choice-weight W` adds a local comparison at
the first differing token after the shared prompt and reply prefix.
It minimizes the negative log probability of the preferred token conditional
on the two alternatives. If the rejected token has no trainable row, its
logit stays frozen. Alternatives that first diverge at the same position
with the same rejected token count once for this local comparison, even
when their continuations differ. The trainer averages over distinct choices
within each prompt, then across prompts. It adds that term to
token supervision and the full sequence preference loss. It requires
`--rejected` and defaults to zero. Set both weights to zero for a supervised
control. Use pairs where the first difference matters to the task. Pairs
with unrelated openings can teach a style preference even if their main
factual difference occurs later. Validation and inference are unchanged.

With `--rejected`, use `--swap-weight W` to compare two prompts
whose preferred and rejected replies trade places. Matching covers the
entire tokenized reply including its end marker. The trainer compares
only the first differing token under each history. Let `a` and `b`
be the two preferred logits minus their respective alternatives. The
loss `log(1 + exp(-(a+b)))` favors assigning each reply to its own
prompt. A fixed bias for one token cancels between the two decisions.
Each distinct pair of replies has equal weight, divided among all
matching prompt pairs. Training and validation form groups separately.

An explicit `--swap-weight 0` reports the same metrics without changing
the update. The option is off by default. A positive weight requires at
least one reciprocal pair in training. In the logs, `swap_order` counts
positive joint margins, while `swap_both` requires both local margins
to be positive. Neither metric scores a freely generated answer. The
default selection criterion is validation loss on the positive tokens.

Use `--valid-rejected FILE` to compare each of a subset of validation
responses to reviewed wrong alternatives with the same prompt. The file
uses the same format as `--rejected` and must match only validation prompts.
The log gives the number of preferred responses with higher probability,
the number of ties and the mean log probability ratio. With multiple
alternatives, `valid_above_all` also counts prompts where the preferred
answer outranks every rejected answer. This uses complete
sequences including the end token, so differences in length matter.
The separate `valid_fork` count compares the two logits at the first
different token of each distinct choice. `fork_ties` counts exact ties.
`valid_fork_all` requires a strict local win at every reviewed choice for
the prompt. These comparisons condition on the intended prefix and ignore
the rest of the response. A third token may outrank both alternatives.
The alternatives never enter the gradients, active vocabulary row selection
or checkpoint choice. Both checkpoint criteria use only positive
validation targets. Use a new cache path for a different
set of alternatives.

Measure actual tool calls on a third set of prompts. Compare runs with
and without `--adapter`, using `--quaerens --effort off --temp 0 --no-ahead`
for both. Use `--max-steps 1` to isolate the first decision. Remove that
option when evaluating explanations and recovery after an unsupported
statement. Check the original question against the submitted formula
even when the independent checker accepts the certificate.

## Training explanations after a tool call

The optional answer adapter uses a separate output projection. In a
training row, start with the user's message or dialogue, then append four
tab-separated fields in order. Supply the tool mode (`decide`, `explain`
or `program`), its formal statement, the literal mode `text`, and the
reviewed explanation. Keep the same question in only one split. The trainer
runs the local solver for each statement. It obtains the result from the
tool and feeds it back through the chat template, including any worked
solution. Only the subsequent assistant reply and its end token contribute
to the loss. A rejected alternative must have the same tokenized context.
After an established result, a rejected alternative can also be a redundant
tool call. Supply its mode and statement in the last two fields in place of
the text response. Only the original evidence call runs. The trainer scores
the proposed extra call as a sequence of tokens. Reserve this comparison
for cases where the original result already settles the entire request.

An established result can answer the wrong question. When a reviewer
identifies that error, a positive answer row can end with `revise-explain`,
`revise-decide` or `revise-program` and a different formal statement.
The trainer runs the second call and requires another established result.
Only the ordinary tool call is a training target. Its result and the
`revise-` annotation stay out of the model input. A rejected alternative
still uses an ordinary mode or `text`. The trainer rejects an unmarked
positive call or an exact repetition of the first statement. The reviewer
must check which question each statement answers and whether the second
call is necessary. A certificate alone cannot establish that.

Within one split, a question may appear with different tool evidence.
For example, pair a correct call followed by an explanation with a
misread call followed by a reviewed revision for the same user message.
The trainer matches each rejected reply to the positive row with the
same question and complete tokenized context up to the response.
It rejects duplicate positive contexts and keeps the entire question
and dialogue on one side of the training and validation split, even
when the supplied calls differ. Reinforcement sampling also accepts
different contexts for one question and samples each group separately.
Inspect the evidence on each group before assigning rewards.

Use `--evidence-weight W` during `--sft --after-tool` to train the
contrast between these decisions. It defaults to zero. A positive
weight requires a training question with both a reviewed revision and
a direct answer under different evidence. Define the score for a
context as the first-token tool logit minus the log of the sum of
exponentials of all other logits, including frozen rows. If these
scores are C on a revision and T on a direct answer, the auxiliary
loss is `log(1 + exp(T - C))`. It averages over all revision and
answer combinations for the same question, then over matched
questions. Its total weight per epoch is W times the number of
positive training tokens. Both contexts use the same optimizer step.
Validation groups only contribute to reporting. Checkpoint selection
defaults to validation token loss.

When matched questions occur, the epoch report includes the mean
`evidence_loss` and two counts across pairs. `evidence_order` counts
strictly positive differences C minus T. `evidence_both` requires the
tool opener to beat every other token on the revision and lose to a
competitor on the direct answer. Ties do not count as correct. A
model can rank two contexts correctly while choosing text for both.
Neither count checks the mathematical meaning of a generated call.

For an answer that follows a rejected call and a successful correction,
insert three tab-separated fields immediately before the final tool mode
and statement. Use `@retry`, the failed mode and the failed statement. For
example, the following is an unlabelled answer probe. The user message
is the first field.

```text
Find x if 3*x=12	@retry	explain	\{x \in \mathbb{R} \mid 3*x=12\}	explain	\{x \in \mathbb{R} \mid 3x=12\}
```

In `--after-tool` mode, SFT, reinforcement sampling and probes replay both
calls. The first must return UNSUPPORTED, and the second must establish a
result. The training loss begins after the second tool response. For SFT,
append the usual `text` and answer fields. A prior dialogue is allowed.
The split key still uses the original user message and prior dialogue,
so changing the attempted calls cannot move the same example into validation.
Review the first rejection in `RETRY_EVIDENCE` and `RETRY_RECORD`, followed by
the current evidence. Earlier phases reject the extra fields to keep the
eventual correction out of their inputs.

Use `@recheck` in place of `@retry` to study a reply after two distinct
statements both produced established results. The first call appears in
`RECHECK_EVIDENCE` and `RECHECK_RECORD`. The second call receives the next
claim ID. Both results are generated by the local engine. These rows test
the answer after a correction. For an unbiased test of whether a model
will request a correction, supply only the first call in the probe.

Each user turn starts with the same proof settings in chat, training and
probes. A mathematical `decide` call asks for the worked solution until
a `decide` or `explain` call establishes a result in that turn. Subsequent
`decide` calls use the ordinary proof document. Explicit `explain` calls
always request the worked solution. A notation lookup, an unsupported
attempt or a program check does not consume that first mathematical
explanation. Both document formats can contain proofs. When comparing
training runs, check that the recorded tool responses still match before
reusing cached features.

```sh
./build/q4 -m /path/to/model.gguf --after-tool --sft answers.tsv \
  --valid answers-dev.tsv --save-adapter answers.q4a
./build/q4 -m /path/to/model.gguf --quaerens --adapter run.q4a \
  --answer-adapter answers.q4a --temp 0
```

In chat the answer projection activates after a single Quaerens call
with one new PROVED, SOLVED or FALSE record, provided no certificate was
rejected. Unresolved requests and notation lookups keep the base projection
unless a repair adapter is explicitly enabled for unsupported statements.
The first-reply and answer files have separate fingerprints. Either can
be used by itself. Loading the answer file leaves the first action unchanged
for an identical input history. The generated explanation is still model
output. Only the recorded verdict states what Quaerens established.

### Learning to recover from unsupported requests

Use `--after-unsupported` for a separate, optional projection trained on
the tool's actual rejection. Each supervised row has the user message or
dialogue followed by four tab-separated fields. Supply the original tool
mode and statement, then the corrected tool mode and statement. A reviewed
clarification can use `text` and its content for the last two fields.
The trainer requires a single new UNSUPPORTED record for the original
request. It also executes each positive correction and requires a fresh
PROVED, SOLVED or FALSE result. The second result never appears in the
input to the correction. Reviewers must check that the new statement
preserves the original task, including signs, domains and hypotheses.

For repair SFT, `--edit-balance B` concentrates a fraction of each
corrected call's token weight on the changes from the rejected call.
The trainer compares the serialized calls, including the mode and
statement, using unit-cost Levenshtein alignment. The tool's response
is outside both spans. An insertion or replacement marks the new
token. A deletion marks the next token the model should emit. Multiple
changes at one position count once. The alignment trims equal ends
and chooses the first minimum-cost split on ties. It uses linear
working memory. An alignment identifies token edits and does not
judge mathematical equivalence.

For a target of length L with K marked positions, each position keeps
a fraction 1 − B of its usual weight. Marked positions also get B L/K
times that usual weight. The total weight of each turn stays fixed,
including any scaling from `--turn-balance`. Clarifications and turns
without marked positions keep their full original weights. Validation
and preference losses are unchanged. An explicit `--edit-balance 0`
only adds the teacher-forced `edit_top1` and `edit_nll` diagnostics
where edits exist. Positive values through 1 require corrected training
calls. This option also works with `--sft-replay`. It changes neither
the feature cache key nor the inference path.

```sh
./build/q4 -m /path/to/model.gguf --after-unsupported --sft retries.tsv \
  --valid retries-dev.tsv --save-adapter retries.q4a
./build/q4 -m /path/to/model.gguf --quaerens --adapter run.q4a \
  --repair-adapter retries.q4a --answer-adapter answers.q4a --temp 0
```

For reinforcement learning, use `--after-unsupported` with the repair
weights and the same input fields up to the original statement. Read the
actual rejection and any subsequent verdict before assigning a reward.
Both follow-up training modes print the original tool message as a
JSON-quoted `TOOL_RECORD` line on the first sample in each group. Check
it for details of the worked solution that the short verdict omits.
The three adapters have distinct fingerprints. A failed tool execution,
a doubtful certificate, a NOT PROVED record or multiple records from one
step cannot activate the repair projection. Providing a repair adapter
does not change how Quaerens or the independent checker decides a claim.

### Reviewing explanation updates

For reviewed reinforcement updates, add `--after-tool` to the command below,
start from an answer adapter and use one message or dialogue followed by
the tool mode and statement per line. Leave out the final `text` and target
fields. The sample report shows the solver verdict before each reply. Read
the complete statement alongside that verdict when assessing an explanation.
Use the same solver, checker and model for replay. A change to the result
tokens invalidates the corresponding cache or review IDs.

For each tool call executed from the generated reply, the review log and
the probe print a short `TOOL` summary followed by an `ACTION_RECORD`.
This JSON string contains the text returned by the tool, including any
later warnings or certificate rejections. Check it before grading. The
record belongs to the sampled action and is included in its review ID.
It is separate from the input evidence in `TOOL_RECORD` and never becomes
part of the prefix for that action. Logs made before this addition lack
these records. Resample before assigning rewards with the new format.

## Comparing replies on the same history

Use `--quaerens --probe FILE` to generate one greedy reply per row. The
input uses the unlabelled review format. For example, these runs test
the base model and a repair adapter on identical failed calls.

```sh
./build/q4 -m /path/to/model.gguf --quaerens --probe retries.tsv \
  --after-unsupported -n 192 > base.out
./build/q4 -m /path/to/model.gguf --quaerens --probe retries.tsv \
  --after-unsupported --repair-adapter retries.q4a -n 192 > adapted.out
```

For the first reply supply just the message or dialogue and optionally
`--adapter FILE`. For a repair or explanation, append a tab, the current
tool mode and another tab followed by the submitted statement. Use
`--after-tool` and optionally `--answer-adapter FILE` for explanations.
The local solver reconstructs the evidence and must return the selected
type of result. Keep reference answers and grades in separate files.

Each row starts with a fresh session. The report includes the actual
evidence, the generated reply and the outcome of any completed tool call.
Truncated replies are recorded without executing them. The probe neither
reads rewards nor writes weights. Inspect the original request as well as
the verdict when reviewing the output. A proof for a changed question
does not validate the repair. Use ordinary chat separately to check which
calls the model actually makes across a whole conversation.

## Reinforcement learning with reviewed replies

Use one distinct, unlabelled prompt per line in `prompts`. Keep the
user's original wording, spelling errors and incomplete notation. Reserve
unseen tasks and paraphrases for evaluation. Each run samples one batch
from an existing adapter, then waits for a review of **every** reply. A
named pipe lets the reviewer see the samples before sending the grades.

```sh
mkfifo grades.pipe
./build/q4 -m /path/to/model.gguf --init-adapter run.q4a \
  --reinforce prompts --samples 3 --seed 123 -n 128 \
  --rewards grades.pipe --save-adapter next.q4a > batch.samples
```

In another terminal, read `batch.samples`. The trainer runs recognized
Quaerens requests locally only when the reply is complete. A reply that
hits its token limit is recorded without running any calls, even if a
tool tag already closed. Compare the submitted task, domain, assumptions,
solver result and truncation status with the user's intent. Check whether a
direct answer or a clarification was appropriate. A checked certificate can
belong to a different question. Record one line per sample in order, with
three tab-separated fields and no header. Use the printed 16-character ID,
a finite reward from -1 to 1 and a nonempty reason. Send the reviewed file
with `cat batch.grades > grades.pipe`. After the run remove the pipe. A regular
file in `--rewards` allows replay. The IDs bind the starting policy, position,
prompt tokens, generated tokens and displayed report. A mismatch cancels
the update. Keep the executable, solver and sampling options fixed for replay.

Sampling uses the full vocabulary. By default each reward is centered on
the mean of the other replies to the same question. Tied groups then give
no signal and a fully tied batch writes no adapter. The optional
`--reward-mix M` subtracts only a fraction (1 − M) of that mean, with M
between zero and one. At one the advantage equals the raw reward. Set M
before sampling. It applies uniformly across groups, including those with
different scores. This can give equal negative reviews a negative update,
but can also increase variance. The log separates groups with distinct
reviews from those with nonzero advantages. A batch with all zero
advantages leaves the weights unchanged.

One REINFORCE update uses the sum of token log probabilities for each
trajectory. Backtracking requires a positive local
surrogate gain and limits KL divergence from the starting policy on observed
prefixes to 0.001 on average and 0.05 at any step. These checks do not measure
generalization. Evaluate the new adapter against its parent on unseen requests,
including ordinary conversation and ambiguous inputs, before adopting it.
