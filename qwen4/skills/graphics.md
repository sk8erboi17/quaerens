---
name: graphics
description: Images, icons, textures, sprites, charts and short animations made by code kept in the project, then looked at and critiqued.
requires: python3, magick, ffmpeg
python: PIL, numpy
---
# Graphics made by code

## Choose the tool
- The user named a tool: use that one, and only that one. If it is not installed (the environment line) or cannot be driven from the shell, say so and stop that part; do not substitute another silently.
- Otherwise, by default: a Python script with Pillow, in a virtualenv of the project.
  `python3 -m venv .venv && .venv/bin/pip install -q pillow` (add numpy if the script needs arrays), then run with `.venv/bin/python`. Record the dependency in `requirements.txt`.
- The script is part of the project (for example `tools/make_icons.py` or `assets/src/gen_texture.py`): it writes the asset where the project expects it, takes its sizes and colors from constants at its top, and can be run again to make the same file. Say in the README or the script's docstring how to run it. Do not name in the files any program you used only to look at the result.

## Making it well
- Draw at 4x the target size and downscale with `Image.LANCZOS` for smooth edges; keep pixel art at its native grid with `Image.NEAREST`.
- Icons: a square canvas, transparent background (RGBA), a simple silhouette that reads at 16 and 32 px, consistent stroke width across a set; export the sizes the platform wants (16, 32, 64, 128, 256, 512; `.ico` via Pillow's `sizes=`; `.icns` with `iconutil` from an `.iconset` folder).
- Textures: tileable means the edges wrap. Make noise or patterns with wrap-around (modulo the size), then check by tiling 2x2 (`magick tex.png -write mpr:t +delete -size 512x512 tile:mpr:t .q4/checks/tiled.png` for a 256 px texture) and looking at the seams.
- Colors from the project's palette (its CSS tokens or design notes) when there is one.
- SVG: write it as text, then rasterize to PNG to look at it: `magick -density 192 -background none icon.svg icon.png`.
- Charts: draw them with the script (Pillow, or the plotting library the project uses), labeled axes and units, then look.
- Animation or video: render frames with the script, assemble with `ffmpeg -y -framerate 24 -i frame_%03d.png -pix_fmt yuv420p anim.mp4`; to look at it, extract frames: `ffmpeg -y -i anim.mp4 -vf "select=eq(n\,0)+eq(n\,12)" -vsync 0 check_%02d.png`, or a strip of frames side by side, `magick frame_000.png frame_006.png frame_012.png frame_018.png +append strip.png` (`montage` fails here for want of a font).

## Check: always look, then critique
Images made only to check (a strip, an enlargement, a 2x2 tiling, a frame) go in `.q4/checks/`: a hidden folder, not part of the output; remove it at the end.
1. `view_image` on the result (for a set, one strip of all of it, `magick a.png b.png c.png +append set.png`; small icons also enlarged, `magick icon16.png -filter point -resize 800% big.png`).
2. Check the facts too: `magick identify file.png` (size, alpha), `file`, the byte size.
3. `critique path=<the asset> image=<what you looked at>` (image can be left out when the asset itself is a PNG/JPEG you looked at): critic = form and finish, brand = fit with the project's style, a11y = legibility at its real size and contrast, fit = size, format, transparency, tiling. Write what you saw wrong in must_fix, fix the script, run it, look and critique again until it passes.
