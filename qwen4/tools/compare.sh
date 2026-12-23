#!/bin/sh
# compare.sh - q4 against the llama.cpp oracle.
#
#   tools/compare.sh MODEL-00001-of-0000N.gguf [CORPUS.txt [CHUNKS]]
#
# 1. tokens:  q4's tokenizer against llama.cpp's on tests/prompts/*.txt
# 2. logits:  last-token logits, both engines one token at a time
#             (q4 --batch 1, llama.cpp --ubatch 1) with GGML's Metal kernel
#             fusions off on both sides; pass only when bit-identical
#    batch:   the same prompts concatenated (twice: 322 tokens) in one batch,
#             the dense prefill path, fusions off: bit-identical
#    image:   with build/llama_mtmd (make oracle) and an mmproj*.gguf next to
#             MODEL or in its parent directory (or MMPROJ=FILE), the llama.cpp
#             test image: identical token layout, image embeddings and logits
# 3. prefill: with CORPUS, compare the last logits of 2300 tokens in chunks
#             of 512: dense-to-sparse, forced QSA, and forced QSA with MTP.
# 4. PPL:     with CORPUS, perplexity of both engines on CHUNKS chunks of 512
#             (default 32), llama-perplexity's convention, default settings
# 5. ahead:   q4 against itself, as it runs (fusions on): the logits of every
#             decode step with the first layer ahead of time and without
#             (--no-ahead), greedy and sampled, dense and --force-qsa:
#             bit-identical, and so is the text
#
# Why fusions off: the Metal backend reorders each graph for concurrency and
# then fuses runs of adjacent ops (e.g. the weighted sum of the 8 experts into
# one kernel that contracts to FMA). The two engines build equivalent graphs
# in a different node order, so a few runs fuse differently and round
# differently in the last bit. Unfused, both execute the same kernels on the
# same operands, and the logits must match exactly. Why one token at a time:
# batches go through mat-mat kernels that round activations to f16, and the
# MoE router has near-ties (two experts within ~1e-5 relative probability)
# that turn last-bit differences into different routings over hundreds of
# tokens, in llama.cpp against itself as well (docs/OPTIMIZATIONS.md,
# "Validation"). Perplexity is the check that is robust to that. Needs: make,
# make tools, make oracle, and ref/llama.cpp/build/bin/llama-perplexity.
set -eu

MODEL=${1:?usage: tools/compare.sh MODEL.gguf [CORPUS.txt [CHUNKS]]}
CORPUS=${2:-}
CHUNKS=${3:-32}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
B=$ROOT/build
REF=$ROOT/ref/llama.cpp/build/bin
TMP=$(mktemp -d "${TMPDIR:-/tmp}/q4cmp.XXXXXX")
trap 'rm -rf "$TMP"' EXIT
fail=0

for f in "$B/q4" "$B/llama_logits" "$B/compare_logits"; do
    [ -x "$f" ] || { echo "missing $f (make, make tools, make oracle)"; exit 2; }
done

echo "== tokens"
awk 'BEGIN {
    for (n = 255; n <= 257; n++) {
        for (i = 0; i < n; i++) printf "a"
        printf "\n"
    }
    for (i = 0; i < 513; i++) printf "abcdefgh"
    printf "<|im_end|>"
    for (i = 0; i < 1025; i++) printf " "
    printf "\n"
}' > "$TMP/long_pieces.txt"
for p in "$ROOT"/tests/prompts/*.txt "$TMP/long_pieces.txt"; do
    n=$(basename "$p" .txt)
    "$B/llama_logits" "$MODEL" "$p" > "$TMP/$n.ref.tok" 2>/dev/null
    "$B/q4" -m "$MODEL" -f "$p" --dump-tokens > "$TMP/$n.q4.tok" 2>/dev/null
    if cmp -s "$TMP/$n.ref.tok" "$TMP/$n.q4.tok"; then
        echo "  $n: identical ($(wc -w < "$TMP/$n.q4.tok" | tr -d ' ') tokens)"
    else
        echo "  $n: DIFFERENT"; fail=1
    fi
done

echo "== logits, one token at a time, Metal fusions off"
for p in "$ROOT"/tests/prompts/*.txt; do
    n=$(basename "$p" .txt)
    GGML_METAL_FUSION_DISABLE=1 "$B/llama_logits" "$MODEL" "$p" "$TMP/$n.ref.f32" --ubatch 1 >/dev/null 2>&1
    GGML_METAL_FUSION_DISABLE=1 "$B/q4" -m "$MODEL" -f "$p" --batch 1 --dump-logits "$TMP/$n.q4.f32" >/dev/null 2>&1
    if cmp -s "$TMP/$n.ref.f32" "$TMP/$n.q4.f32"; then
        echo "  $n: bit-identical"
    else
        fail=1
        echo "  $n: DIFFERENT  $("$B/compare_logits" "$TMP/$n.ref.f32" "$TMP/$n.q4.f32" || true)"
    fi
done

echo "== pool mask reused across one-token batches, Metal fusions off"
GGML_METAL_FUSION_DISABLE=1 "$B/q4" -m "$MODEL" -f "$ROOT/tests/prompts/code_special.txt" \
    --batch 1 --force-qsa --dump-logits "$TMP/pool.q4.f32" >/dev/null 2>&1
if cmp -s "$TMP/code_special.ref.f32" "$TMP/pool.q4.f32"; then
    echo "  bit-identical"
else
    fail=1
    echo "  DIFFERENT  $("$B/compare_logits" "$TMP/code_special.ref.f32" "$TMP/pool.q4.f32" || true)"
fi

echo "== logits, the prompts above in one batch, Metal fusions off"
cat "$ROOT"/tests/prompts/*.txt "$ROOT"/tests/prompts/*.txt > "$TMP/batch.txt"
GGML_METAL_FUSION_DISABLE=1 "$B/llama_logits" "$MODEL" "$TMP/batch.txt" "$TMP/batch.ref.f32" >/dev/null 2>&1
GGML_METAL_FUSION_DISABLE=1 "$B/q4" -m "$MODEL" -f "$TMP/batch.txt" --dump-logits "$TMP/batch.q4.f32" >/dev/null 2>&1
if cmp -s "$TMP/batch.ref.f32" "$TMP/batch.q4.f32"; then
    echo "  bit-identical ($("$B/q4" -m "$MODEL" -f "$TMP/batch.txt" --dump-tokens 2>/dev/null | wc -w | tr -d ' ') tokens)"
else
    fail=1
    echo "  DIFFERENT  $("$B/compare_logits" "$TMP/batch.ref.f32" "$TMP/batch.q4.f32" || true)"
fi

for batch in 8 293; do
    echo "== repeated PLE inputs across ${batch}-token chunks, Metal fusions off"
    runs=19
    if [ "$batch" -eq 293 ]; then runs=730; fi
    awk -v runs="$runs" 'BEGIN {
        printf "The mask "
        for (i = 0; i < 152; i++) printf "a"
        printf " shaped an image.\n"
        for (i = 0; i < runs; i++) printf "<|im_end|>"
        printf " another row.\n"
        for (i = 0; i < 107; i++) printf "b"
    }' > "$TMP/runs.txt"
    GGML_METAL_FUSION_DISABLE=1 "$B/llama_logits" "$MODEL" "$TMP/runs.txt" "$TMP/runs.ref.f32" --ubatch "$batch" >/dev/null 2>&1
    GGML_METAL_FUSION_DISABLE=1 "$B/q4" -m "$MODEL" -f "$TMP/runs.txt" --batch "$batch" --dump-logits "$TMP/runs.q4.f32" >/dev/null 2>&1
    if cmp -s "$TMP/runs.ref.f32" "$TMP/runs.q4.f32"; then
        echo "  bit-identical"
    else
        fail=1
        echo "  DIFFERENT  $("$B/compare_logits" "$TMP/runs.ref.f32" "$TMP/runs.q4.f32" || true)"
    fi
done

# an image, when the projector and the mtmd oracle are there
MMPROJ=${MMPROJ:-$(ls "$(dirname "$MODEL")"/mmproj*.gguf "$(dirname "$MODEL")"/../mmproj*.gguf 2>/dev/null | head -1)}
IMG=$ROOT/ref/llama.cpp/tools/mtmd/test-1.jpeg
if [ -n "$MMPROJ" ] && [ -x "$B/llama_mtmd" ] && [ -f "$IMG" ]; then
    echo "== image ($(basename "$MMPROJ"), $(basename "$IMG")): layout, embeddings, logits with Metal fusions off"
    printf '<|im_start|>user\n<__media__>Describe this image in one sentence.<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n' > "$TMP/img.txt"
    "$B/llama_mtmd" "$MODEL" "$MMPROJ" "$TMP/img.txt" --image "$IMG" --embd-out "$TMP/img.ref.embd" > "$TMP/img.ref.layout" 2>/dev/null
    "$B/q4" -m "$MODEL" --mmproj "$MMPROJ" -f "$TMP/img.txt" --image "$IMG" --dump-tokens > "$TMP/img.q4.layout" 2>/dev/null
    "$B/q4" -m "$MODEL" --mmproj "$MMPROJ" -f "$TMP/img.txt" --image "$IMG" --dump-image-embd "$TMP/img.q4.embd" >/dev/null 2>&1
    GGML_METAL_FUSION_DISABLE=1 "$B/llama_mtmd" "$MODEL" "$MMPROJ" "$TMP/img.txt" "$TMP/img.ref.f32" --image "$IMG" >/dev/null 2>&1
    GGML_METAL_FUSION_DISABLE=1 "$B/q4" -m "$MODEL" --mmproj "$MMPROJ" -f "$TMP/img.txt" --image "$IMG" \
        --dump-logits "$TMP/img.q4.f32" >/dev/null 2>&1
    for k in layout embd f32; do
        if cmp -s "$TMP/img.ref.$k" "$TMP/img.q4.$k"; then
            echo "  $k: identical"
        else
            fail=1
            echo "  $k: DIFFERENT"
        fi
    done
else
    echo "== image: skipped (needs build/llama_mtmd and an mmproj*.gguf next to MODEL, or MMPROJ=FILE)"
fi

if [ -n "$CORPUS" ]; then
    echo "== last logits after 2300 tokens in chunks of 512, Metal fusions off"
    GGML_METAL_FUSION_DISABLE=1 "$B/llama_logits" "$MODEL" "$CORPUS" "$TMP/qsa.ref.f32" --n 2300 >/dev/null 2>&1
    prefill() {
        label=$1; shift
        GGML_METAL_FUSION_DISABLE=1 "$B/q4" -m "$MODEL" -f "$CORPUS" --n-prompt 2300 "$@" --dump-logits "$TMP/qsa.q4.f32" >/dev/null 2>&1
        if cmp -s "$TMP/qsa.ref.f32" "$TMP/qsa.q4.f32"; then
            echo "  $label: bit-identical"
        else
            fail=1
            echo "  $label: DIFFERENT  $("$B/compare_logits" "$TMP/qsa.ref.f32" "$TMP/qsa.q4.f32" || true)"
        fi
    }
    prefill "dense prefix, sparse final chunk"
    prefill "sparse throughout" --force-qsa
    prefill "sparse with MTP state" --force-qsa --mtp

    echo "== perplexity, $CHUNKS chunks of 512"
    q=$("$B/q4" -m "$MODEL" --ppl "$CORPUS" --ppl-chunks "$CHUNKS" 2>/dev/null | grep '^PPL')
    echo "  q4:        $q"
    if [ -x "$REF/llama-perplexity" ]; then
        r=$("$REF/llama-perplexity" -m "$MODEL" -f "$CORPUS" -c 512 -b 512 --chunks "$CHUNKS" -fa on 2>&1 | grep 'Final estimate')
        echo "  llama.cpp: ${r#*Final estimate: }"
    else
        echo "  llama.cpp: build ref/llama.cpp target llama-perplexity to compare"
    fi
fi

echo "== the first layer ahead of time against --no-ahead, up to 96 decode steps"
p=$ROOT/tests/prompts/$(ls "$ROOT/tests/prompts" | head -1)
ahead() {   # name, then q4 options
    n=$1; shift
    "$B/q4" -m "$MODEL" -f "$p" -n 97 --dump-steps "$TMP/a.f32" "$@" > "$TMP/a.txt" 2>/dev/null
    "$B/q4" -m "$MODEL" -f "$p" -n 97 --dump-steps "$TMP/b.f32" --no-ahead "$@" > "$TMP/b.txt" 2>/dev/null
    if [ -s "$TMP/a.f32" ] && cmp -s "$TMP/a.f32" "$TMP/b.f32" && cmp -s "$TMP/a.txt" "$TMP/b.txt"; then
        echo "  $n: bit-identical"
    else
        fail=1
        echo "  $n: DIFFERENT"
    fi
}
ahead "greedy"
ahead "sampled" --temp 0.9 --top-k 40 --seed 7
ahead "greedy, --force-qsa" --force-qsa
ahead "sampled, --force-qsa" --force-qsa --temp 0.9 --top-k 40 --seed 7

echo "== CPU speculative rollback, dense and sparse attention"
printf '# q4\n\nAn inference engine for **Qwen4-35B-A3B** in C11.' > "$TMP/cpu.txt"
for path in dense sparse; do
    set --
    if [ "$path" = sparse ]; then set -- --force-qsa; fi
    Q4_MTP_PAUSE=0 "$B/q4" -m "$MODEL" -f "$TMP/cpu.txt" --cpu --mtp --temp 0 --ple-warm off \
        --n-prompt 12 --batch 4 -n 6 "$@" --dump-steps "$TMP/cpu.$path.f32" > "$TMP/cpu.$path.out" 2>/dev/null
done
if [ -s "$TMP/cpu.dense.f32" ] && cmp -s "$TMP/cpu.dense.f32" "$TMP/cpu.sparse.f32" &&
        cmp -s "$TMP/cpu.dense.out" "$TMP/cpu.sparse.out"; then
    echo "  bit-identical"
else
    fail=1
    echo "  DIFFERENT"
fi

echo "== MTP prompt cache, cold start, restored prefix and truncated snapshot"
cache_run() {
    Q4_MTP_PAUSE=0 "$B/q4" -m "$MODEL" -f "$ROOT/README.md" --n-prompt 300 --ctx 512 \
        --batch 32 --mtp --temp 0 --ple-warm off -n 6 --prompt-cache "$TMP/prompt.snap" \
        --dump-steps "$TMP/cache.$1.f32" > "$TMP/cache.$1.out" 2> "$TMP/cache.$1.log"
}
cache_run cold
cp "$TMP/prompt.snap" "$TMP/original.snap"
touch -t 200001010000 "$TMP/prompt.snap" "$TMP/cache.stamp"
cache_run hit
if [ "$TMP/prompt.snap" -nt "$TMP/cache.stamp" ]; then
    echo "  cache hit rewrote the snapshot"
    fail=1
fi
dd if="$TMP/original.snap" of="$TMP/prompt.snap" bs=65536 count=96 2>/dev/null
cache_run recovered
if grep -q 'is damaged' "$TMP/cache.recovered.log" &&
        cmp -s "$TMP/original.snap" "$TMP/prompt.snap" && [ -s "$TMP/cache.cold.f32" ]; then
    for mode in hit recovered; do
        if cmp -s "$TMP/cache.cold.f32" "$TMP/cache.$mode.f32" && cmp -s "$TMP/cache.cold.out" "$TMP/cache.$mode.out"; then
            echo "  $mode: bit-identical"
        else
            echo "  $mode: DIFFERENT"
            fail=1
        fi
    done
else
    echo "  failed to restore the damaged snapshot"
    fail=1
fi

[ $fail -eq 0 ] && echo "PASS" || echo "FAIL"
exit $fail
