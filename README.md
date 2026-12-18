[![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/airdropmenn-max/robot-bake-bread-r2/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/airdropmenn-max/robot-bake-bread-r2/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

# The Little Baker and the Impossible Loaf

Entry for the make.fun bounty **One Image: A Friendly Robot Trying to Bake
Bread** — a tiny, earnest kitchen robot, dusted in flour and wearing a tilted
chef hat, apron and red neckerchief, proudly hoisting a hilariously lopsided
sourdough loaf bigger than itself. Knees bent, one foot on tiptoe, eyes
glued to the loaf, teeth gritted in strained-but-proud effort, while the
loaf's right side droops under its own ambition. One clean comic idea,
readable at a glance and at 300px, against a decluttered warm spotlight
kitchen with only a faint oven silhouette.

## How it works

- `render.py` — deterministic renderer using only the Python standard
  library. It draws analytic shapes (ellipses, capsules, polygons) with
  distance-based anti-aliasing and continuous per-pixel gradients (no
  stepped banding), then encodes the 1024x1024 PNG with a pure
  `zlib`+`struct` encoder. Same bytes on every run.
- `entry.png` — the rendered artwork (1024x1024, under 1 MiB).
- `main.py` — copies `entry.png` to `$MAKEFUN_OUTPUT_DIR/entry.png`
  (default `/output/entry.png`). No Pillow, fonts, or network needed.

Run it:

```sh
python3 render.py entry.png   # regenerate the artwork
python3 main.py               # write /output/entry.png
```
