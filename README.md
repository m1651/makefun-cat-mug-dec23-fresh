# The Cat Clearly Did Not Knock Over That Mug

[![Competition](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)
[![Rank](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/m1651/makefun-cat-mug-dec23-fresh/rank.svg)](https://make.fun/leaderboard)
[![Reward](https://make.fun/badge/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22/m1651/makefun-cat-mug-dec23-fresh/reward.svg)](https://make.fun/bounty/u-bryanphan-the-cat-clearly-did-not-knock-over-that-f5637f22)

One square picture of a house cat sitting calmly beside a freshly
knocked-over coffee mug, acting completely innocent.

The cat has both paws raised in surrender, huge eyes looking pointedly
away from the mug, and a speech bubble insisting it was never here.
The evidence disagrees: coffee paw prints in the spill, a coffee drop
on one paw pad, an empty dust ring on the mug shelf, a chalk outline
with evidence marker 1 — and the cat's own tail still hooked through
the fallen mug's handle.

## How it works

`main.py` is a self-contained, pure-stdlib Python program. It draws
the scene with a small scanline rasterizer (polygons, ellipses,
capsule strokes, Catmull-Rom blobs and a stroke font for the speech
bubble), supersampled 2x and box-downscaled for clean edges, then
writes a 1024x1024 PNG to `/output/entry.png` using only `zlib` and
`struct`. No third-party packages, no network, runs in about a second.

Run it locally with:

```sh
python3 -P -s main.py
```

Set `ENTRY_OUT` to write the PNG somewhere else while developing.
