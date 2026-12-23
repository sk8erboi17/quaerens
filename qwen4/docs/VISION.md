# Image input

## Mistral 5 Nano

Nano reads PNG and JPEG through the Pixtral encoder embedded in the GGUF.
Use `--image` or attach an image in a conversation. Omit `--mmproj`.
Each image contributes its patch embeddings and the row separators
`[IMG_BREAK]` and `[IMG_END]` to the context. q4 retains the image spans
for subsequent turns and rebuilds them from saved images on resume.

If the backend reports non-finite embeddings, q4 logs the failure and
retries with a smaller image, first at 640 pixels and then at 448 pixels
on the long side when those sizes reduce the input. It never sends a
failed embedding to the model. The RGB path and retries use private
temporary PNGs. The agent converts local Mobbin WebP references separately
before encoding. See [Mobbin and design checks](AGENT.md#design).

## Qwen4

Qwen4 reads images through the vision projector published with the model
(`mmproj-F16.gguf`, projector type `qwen3vl_merger`). The pipeline is C on
GGML, written from llama.cpp's libmtmd (`tools/mtmd`), and it is checked
against libmtmd bit for bit: the same image tokens, the same image embeddings
and the same logits (section 4).

## 1. Use

```sh
M=Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf
./build/q4 -m $M --chat -p "What is in this picture?" --image photo.jpg
./build/q4 -m $M -f prompt.txt --image a.png --image b.png   # one <__media__> per image in prompt.txt
./build/q4 -m $M --chat                                      # then drop or paste a file into the line
```

- `--image FILE` (up to 16). Each `<__media__>` in the prompt marks where an
  image goes, in order. Without markers the images go before the text.
- `--mmproj FILE` selects the projector. By default q4 uses the first
  `mmproj*.gguf`, by name, next to the model or in its parent directory; else
  it looks in the directories beside the model's, and there takes only a
  projector made for this model: type `qwen3vl_merger`, `projection_dim`
  equal to the model's `n_embd`, the model's own `general.name` (read from the
  projector's metadata, no tensor loaded). That is how antirez's single file,
  kept in `~/models/ds4/`, finds the projector of unsloth's set in
  `~/models/Qwen4-35B-A3B-GGUF/` (section 4). It is loaded at the first image
  (about 40 to 90 ms).
- In chat, a word of the line that names a readable image file is attached
  where it stands. The word can be typed, pasted, or dropped on the terminal.
  macOS terminals insert a dropped file as its path, with a backslash before
  each space. Quoted paths, `file://` URLs and `~/` work too. A paste made only
  of image paths is folded by linenoise and shown as `[Image #N]`, where N
  counts the images earlier in the line. On Enter the images are decoded and
  encoded, and a gray line reports each one:
  `[Image #1: photo.jpg, 640x488 -> 640x480, 300 tokens, 358 ms]`.
- Ctrl-V attaches what is on the clipboard (macOS): a copied picture, which
  a terminal cannot paste, saved to a temporary PNG; or a copied image file.
  A terminal that pastes the bare name of a file copied in the Finder is
  corrected: the name becomes the file's path (`src/qwen4_chat.c`).
- Formats: whatever stb_image 2.34 decodes (JPEG, PNG, BMP, GIF, TGA, PSD, HDR,
  PIC, PNM). HEIC is not among them: convert it with `sips -s format jpeg`.
- `--dump-tokens` with images prints the layout that `tools/llama_mtmd` prints:
  `T ids...` for each text chunk and `I nx ny tokens positions` for each image.
  `--dump-image-embd FILE` writes the first image's embeddings (float32).
- A prompt with images is never stored in or restored from `--prompt-cache`.

## 2. The encoder (`src/qwen4.c`)

| Step | What it does | Reference |
|---|---|---|
| decode | `stbi_load(path, 3 channels)`, `third_party/stb` | `mtmd-helper.cpp`, the same stb_image |
| size | 32-pixel multiples (patch 16 × merge 2), 8 to 4096 tiles of 32×32: rounded, then scaled down (floor) or up (ceil) by √(area ratio), float math | `calc_size_preserved_ratio` |
| resize | Pillow's bicubic (a = −0.5): double weights normalized per pixel, 22-bit fixed point, horizontal then vertical pass, a pass skipped when its size is unchanged | `img_tool::resize`, Pillow `ImagingResample` |
| normalize | x / 255, then (x − 0.5) / 0.5, planar RGB | `normalize_image_u8_to_f32` |
| ViT | patch embedding (two 16×16 convolutions, summed), patches reordered in 2×2 merge order, learned 48×48 position embeddings (bilinear, align corners, when the grid differs), 27 blocks of LayerNorm, attention with 2D M-RoPE (vision type, sections 18/18/18/18), flash attention with F32 accumulation, GELU MLP | `clip.cpp`, `models/qwen3vl.cpp` |
| merger | post-LayerNorm, 2×2 patches concatenated (4608), Linear, GELU, Linear to 2048 = the text model's width | same |

An image of W×H pixels after resizing gives (W/32)·(H/32) tokens, at most 4096.

## 3. In the text model (`src/qwen4.c`, `src/qwen4_chat.c`)

- **Tokens.** `<|vision_start|>` (248053), then one embedding per image token
  in place of a `tok_embd` row, unscaled, then `<|vision_end|>` (248054). Each
  text piece around a marker is tokenized on its own, as `mtmd_tokenize`
  does.
- **Positions.** M-RoPE planes (t, y, x). Image token k of an nx×ny grid that
  starts at text position p is at (p, p + k / nx, p + k % nx). The next text
  token is at p + max(nx, ny), so the positions are no longer the cell
  indices. The session keeps them per cell (`cell_pos`), and the prompt
  snapshot format is version 2.
- **Causal mask.** It runs over cells. The reference masks a key at the same t
  when its (y, x) comes after the query's in raster order (`is_2d_gt`), which
  is cell order inside an image.
- **QSA pools.** llama.cpp groups a sequence's cells sorted by (position, cell)
  (`indexer_kpool_by_order`), which is cell order here. A pooled key is
  rotated at the (t, y, x) of its first member.
- **n-gram (PLE).** Image cells hash as token `qwen4exp.ple.image_token_id`
  (248056). Their n-gram predecessors are the previous cells.

## 4. Validation

`tools/llama_mtmd.c` is the oracle: libmtmd plus llama.cpp. It prints the
token layout, writes the first image's embeddings (`--embd-out`) and the last
logits, and traces ViT tensors (`--trace-vit`) and text tensors (`--trace`)
under the names that `Q4_TRACE=1` uses. `tools/compare.sh` runs the image
check when it finds the projector.

All checks against llama.cpp, with Metal fusions off for the logits:

| Image | Resized to | Grid | Tokens | Layout | Embeddings | Logits |
|---|---|---|---|---|---|---|
| `test-1.jpeg` 640×488 (llama.cpp's) | 640×480 | 20×15 | 300 | identical | bit-identical | bit-identical |
| 512×512 PNG | 512×512 | 16×16 | 256 | identical | bit-identical | bit-identical |
| 768×768 JPEG (grid 48: no interpolation) | 768×768 | 24×24 | 576 | identical | bit-identical | bit-identical |
| 3000×2000 JPEG (scaled down) | 2496×1664 | 78×52 | 4056 | identical | bit-identical | bit-identical |
| 60×40 PNG (scaled up) | 128×96 | 4×3 | 12 | identical | bit-identical | bit-identical |
| 333×900 JPEG | 320×896 | 10×28 | 280 | identical | bit-identical | bit-identical |
| 333×900 and 512×512 in one prompt | | | 536 | identical | | bit-identical |

The embeddings are bit-identical with the fusions on, too. The 4056-token
image crosses the 2051-token dense regime in q4's 512-token chunks.

**The batch kernel.** Validating the images turned up a difference that is
not about images. llama.cpp always attends through the QSA selection mask,
with an `n_kv_max` hint that makes Metal use its sparse attention kernel. On a
batch, q4's dense regime used the dense kernel, which rounds differently: KL
0.025 on the image prompt and 0.2 on a 322-token text prompt. A batch now
passes the same hint (section 2 of `docs/OPTIMIZATIONS.md`), and
`tools/compare.sh` checks a 322-token batch.

**A reference quirk to avoid when validating.** When llama.cpp splits an
image across ubatches, the n-gram predecessors of the first tokens of a later
ubatch are looked up by position. All the image's tokens share t, so the
lookup lands on the text before the image instead of the previous image
tokens. On the 4056-token image in ubatches of 512, the reference differs
from itself in one ubatch by KL 0.017. q4 uses cell order at any chunking and
matches the single-ubatch reference. That is why the oracle keeps an image in
one ubatch (`--batch`, default 4096).

**antirez's file** (`Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf`, 2026-12-09). It
carries no projector, and none lies beside it, so before this date it ran
without vision. unsloth's `mmproj-F16.gguf` fits it: the same architecture,
`n_embd` 2048, the same image tokens (`<|vision_start|>` 248053,
`<|vision_end|>` 248054; the two vocabularies differ only in the names of
243 reserved tokens), the projector's `general.name` is the model's. The
embeddings of a 1280×800 screenshot are bit-identical whichever of the two
model files is loaded (`--dump-image-embd`, `cmp`). Found without
`--mmproj` (section 1), it read the text of that screenshot in full, named
a red circle on the left and a blue square on the right of a drawn image,
and in the agent `see_page` at 390 pixels gave a page's header and button
colors and the button's label correctly.

## 5. Speed

Encode time in a fresh process, Apple M2 Max, two runs each, alternated. q4's
time includes decoding the file; llama.cpp's (`mtmd_encode_chunk`) does not.

| Image | Tokens | q4 | llama.cpp |
|---|---|---|---|
| 640×480 | 300 | 358, 360 ms | 351, 351 ms |
| 768×768 | 576 | 689, 686 ms | 672, 676 ms |
| 2496×1664 | 4056 | 11.7, 12.7 s | 11.3, 12.4 s |

ViT attention over all patches is quadratic: 16224 patches (13.5 times
1200) take about 32 times as long. Ideas are in `docs/OPTIMIZATIONS.md`, section 5.
