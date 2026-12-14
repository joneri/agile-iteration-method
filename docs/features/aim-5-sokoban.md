# The Sokoban test in the AIM 5 film

[Watch the film](https://joneri.github.io/agile-iteration-method/#film) · [Try a failure in AIM School](https://joneri.github.io/agile-iteration-method/school.html#lesson-3)

## What the agents built

GPT-6 Luna built a browser puzzle editor, then added solution recording and
replay to the same project. GPT-6.3 Astra reviewed anonymized final products
and code with the same rubric. Both used high reasoning effort. These are the
three methods shown in the film, with three independent builds per method.

| Method | Product /100 | Code /100 | Sum /200 | Build time | Build tokens | Builds with critical defects |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AIM 5 | 82 | 70 | 152 | 22.4 min | 6.01 M | 3/3 |
| Superpowers | 80 | 72 | 152 | 27.8 min | 7.39 M | 2/3 |
| Pocock | 84 | 66 | 150 | 32.9 min | 11.14 M | 2/3 |

Each score, duration and token count is a median across three builds. The
combined column adds the product and code medians with equal weight. Time
and tokens are separate measures. AIM used 32% less build time and 46% fewer
tokens than Pocock, and 19% less time and 19% fewer tokens than Superpowers.
Percentages use unrounded medians. Jonas Eriksson chose AIM as his overall
winner on this mix of quality and efficiency. Pocock led on product score.
Superpowers led on code score.

## What the tests missed

All 17 delivered AIM tests passed. Each build could still give credit to the
wrong puzzle version. In one case the player saved Harbor, switched to Play
and won in one move on a previous board. Harbor required three moves.
Another route loaded the right puzzle. A test that began by reopening the
board could miss the error.

Try the same user action before and after reload. Use two versions with
different expected outcomes. Check which version actually received the win.

## Inspect the evidence

Read the [initial brief](../../experiments/luna-sokoban/brief.md),
[follow-up](../../experiments/luna-sokoban/follow-up.md),
[scoring rubric](../../experiments/luna-sokoban/rubric.json) and
[recorded comparison](../../experiments/aim5-rc4/results-2026-12-13.json).
The AIM 5 runs are 20, 21 and 22 in the RC4 group. The public records include
scores and fingerprints. The large local workspaces and screen recordings
are outside this repository.

From the repository root, recompute the comparison with Python 3.

```sh
python3 experiments/aim5-rc4/comparison.py
```

The script verifies the saved assessment data and the original decision
rule. That rule required both score leads and zero critical defects. The film
gives the author's overall judgment across quality and efficiency.
