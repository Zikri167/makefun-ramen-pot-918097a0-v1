# makefun-ramen-pot-918097a0-v1

[![make.fun competition](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)
[![rank](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/Zikri167/makefun-ramen-pot-918097a0-v1/rank.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-eight-arms-one-ramen-pot-918097a0/Zikri167/makefun-ramen-pot-918097a0-v1/reward.svg)](https://make.fun/bounty/u-bryanphan-eight-arms-one-ramen-pot-918097a0)

Eight Arms, One Ramen Pot: a determined octopus chef in a white hachimaki
headband runs a tiny, warm ramen counter at night, doing eight jobs at once.
One arm holds up the order ticket, one lifts a dripping noodle strainer, one
stirs the big steaming broth pot, one wipes the counter, one serves a loaded
bowl of ramen, one sprinkles green onion over it, one pours broth from a
teapot, and the last rings the service bell. A cat lifting noodles with
chopsticks, an amazed rabbit with paws in the air, and a blue bird with a
spoon wait at the counter under paper lanterns and an indigo noren curtain.

## Run

```sh
python3 main.py
```

This writes a 1024x1024 PNG to `/output/entry.png`. An optional first
argument sets an alternative output path, for example
`python3 main.py preview.png`.

The program is pure Python standard library only: no Pillow, no external
packages, no network, no image assets. It draws the scene with its own
vector rasterizer (ellipses, scanline polygons, tapered bezier tentacles,
alpha-blended steam and lamplight) at 2x supersampling, downsamples with a
warm vignette, and encodes the PNG by hand. Output is fully deterministic:
every run produces byte-identical results.
