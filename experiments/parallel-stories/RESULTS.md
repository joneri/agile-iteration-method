# Ticket counter implementation check

This local exercise tested one combined delivery, four Stories and one owner
decision. The [comparison protocol](README.md#future-comparison) is still to
be run. No models or methods are ranked here.

## What changed from 5.2.0

With one ticket order as the original Intent, the 5.2.0 default
`independent_branches` graph and Story mapping produced one writer for all
four Stories. A manually supplied graph could express more. The new planner
accepts inspected Story scopes under the same Intent. The candidate selected
Native and produced three immediately eligible writers and one consumer
waiting on all three, followed by one independent review.

The receiving agent derived the Story boundaries and prerequisites from the
[brief](TASK.md), supplied them to the installed-layout entry point and
dispatched the workers. The script verified readiness and created no model
sessions. This establishes the integration path. How reliably each host chooses
it from a fresh natural-language request remains a benchmark question.

## One live exercise

A disposable Git project used the packaged entry points, synthetic scoped
plan authority and one target ledger. No final owner decision was supplied.
The three rules started from the same commit. Their writers received the
brief and their specific interfaces. A separate reviewer examined the rules
before the dependent receipt writer started.

| Assignment | Worker commit | Integration on the fixture branch | Prerequisites |
| --- | --- | --- | --- |
| Base fare | `2a2b125` | `2e1a712` | Initial `becbe5f` |
| Age concession | `3a1270a` | `ceff32c` | Initial `becbe5f` |
| Zone fee | `523a264` | `c23ead3` | Initial `becbe5f` |
| Save and retrieve | `aeaf840` | `0eeb104` | All three rules at `c23ead3` |

Three Story attempts were active in the same ledger. The workers' reported
execution windows relative to the first start were 0–10, 7–19 and 15–26
seconds. Adjacent pairs overlapped. All three were not simultaneously writing
in this run. Four worktrees were integrated and automatically removed. All
four core reviews and the final review were recorded. The fixture reached
`acceptance` with a single pending decision covering four Stories.

The independent reviewer checked 976 combinations and 23 invalid inputs
for the three pricing rules. On the integrated CLI the reviewer checked
48 boundary orders on screen, on disk and after a cold lookup, 34 negative
requests and a same-ID race. Nine product regression tests passed. A weekend
ticket for a 17-year-old in four zones cost 2,700 cents. No integration
rework was needed. Disk exhaustion and interrupted receipt writes were
outside the exercise. End-to-end comparative agent timing, price, reasoning
setting and token totals are unknown. The coordinator also worked on AIM
itself between test actions.

## Mechanical calibration

The commands in [Quick integration check](README.md#quick-integration-check)
use fixed reference writers, including a rendezvous for measurable overlap.
Rows are individual runs. Validation and cleanup checks were strengthened
between the early and later runs.

| Environment | Serial seconds | Three worker processes, seconds |
| --- | ---: | ---: |
| Early implementation, first run | 4.88 | 4.14 |
| Early implementation, repeat | 4.70 | 4.05 |
| Later implementation during AIM regression tests | 5.80 | 7.21 |
| Later implementation after regression tests | 8.22 | 7.04 |

Every pair produced the same integrated Git tree
`4ca3fd7a1612c87338853838e9670d002538e785`. The last run measured a common
open-write interval of 1.624 ms across three processes. Four injected faults
survived the component checks and failed the clerk's journey. Process startup,
checkout operations and verification can dominate such small changes.
This calibration cannot establish a model speed advantage.

## Reproduce the critical checks

From the source root run

```sh
PYTHONPATH=tests python3 -m unittest test_aim_auto_plan test_aim_scheduling test_aim_workspaces test_aim_isolation test_aim_parallel_stories
python3 -B experiments/parallel-stories/test_calibration.py
python3 -B experiments/parallel-stories/calibrate.py
```

The tests cover automated grouping and scheduling, constrained capacity,
attempt ownership, resuming another active Story, conflicting paths,
a semantic failure with a clean Git merge, dirty and hidden edits,
replay after fast-forward, branch changes, cleanup and separate decisions.
The fixture commit IDs identify the local exercise. Reproducing it generates
new commits in a temporary repository.
