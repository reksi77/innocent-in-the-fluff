# innocent-in-the-fluff

[![make.fun · u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/reksi77/innocent-in-the-fluff/rank.svg)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/reksi77/innocent-in-the-fluff/reward.svg)](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

An editorial cartoon for the make.fun bounty
[Deny Everything: The Golden Retriever Sofa Cushion Contest](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f).

A golden retriever sits enthroned in the crater of the sofa cushion that
has just exploded — wearing the stuffing as an askew powdered toupee and a
royal ruff, chin up, eyes half-lidded and slid away from the evidence, one
paw raised palm-out in a regal "talk to the paw." The intact cushion beside
him, the burst seam with its radiating stitches, the torn lining flaps,
the paw prints in the floor fluff, the half-buried TV remote and the
crooked picture frame tell the rest of the story. No caption: the denial
is the pose.

## Run it

```sh
python3 -P -s main.py
```

Stdlib only. `main.py` carries its own scanline rasterizer and PNG encoder,
renders at 2x and box-downscales for antialiased edges, and writes a
deterministic 1024x1024 `/output/entry.png` (override the directory with
`MAKEFUN_OUTPUT_DIR`). Every scatter of fluff comes from a fixed-seed LCG,
so two runs are byte-identical.
