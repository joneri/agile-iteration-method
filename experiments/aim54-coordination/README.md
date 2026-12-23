# AIM 5.4 candidate · coordination checks

The same small receipt application ran in two empty project directories.
It saves a half-price order, rounds a half cent up and reopens the receipt
in another process. The test checks the stored file before reopening it,
including adjacent prices, the smallest positive amount and a final new price.

| Repeated CLI journey | v5.3.0 | Candidate | Reduction |
| --- | ---: | ---: | ---: |
| Calls through the writer start | 9 | 6 | 33.3% |
| AIM calls through the final owner question | 22 | 17 | 22.7% |
| JSON input bytes | 8,747 | 6,937 | 20.7% |
| Standard output bytes | 76,924 | 16,364 | 78.7% |

The baseline uses the shipped v5.3.0 skill at
`8d5365f637b29cccdf50d5a9ba3866fccd41d33b` and its compact mutation receipts.
The candidate uses the packaged stage, pulse, event and delta paths.
Both include plan approval, activation, dispatch checks, writer evidence,
independent core and integrated review records, a quality measurement and
the final owner question. Neither accepts the delivery. The harness supplies
synthetic actors and decisions and runs the application locally. Counts
exclude the test runner, direct fixture file access, application calls,
host tools, wrapper scripts, prompts and model context. Byte counts can
vary with serialization. This demonstrates a reduction in command traffic.
It does not measure model steps, cost, speed or independent defect detection.

## Reproduce from the repository root

```sh
BASE=$(mktemp -d)
git archive v5.3.0 skills/agile-iteration-method | tar -x -C "$BASE"
python3 experiments/aim54-coordination/compare.py "$BASE"
PYTHONPATH=tests:scripts python3 -m unittest test_aim_auto_plan test_aim_behavior test_aim_coordination test_aim_usage test_aim_scheduling test_aim_core_continuation test_aim_model_pool
```

The tests also inject four material gaps after a successful self-check,
then require a correction and fresh independent assessment. A changed input,
a mismatched model and a rejected dispatch cannot unlock expansion.
Interruption tests cover ambiguous stops, late and duplicate notifications,
a sibling that keeps running and a delivery that must remain blocked.

## Behavior, waiting and ownership checks

The 23 December follow-up uses disposable receipt and document projects.
The receipt application writes into a separate temporary store so runtime
data cannot be mistaken for a source edit. The table above reflects the
rerun with the new writer baseline. Each version reached the owner question.

| Question | Reproduction and observed result |
| --- | --- |
| Can one working mode hide a broken one? | A Python receipt consumer reads the price via print and email, new and saved. Two saved totals first fail. Fixing only email still leaves print red. Correcting both passes all four checks. |
| Can a correction skip the failure? | A new writer inherits the open material finding after a confirmed stop. A pass alone, a relaxed expectation or a changed source fails. The same failing and passing check allows independent re-review. The integrated review test also exercises rework through validation. |
| Can the coordinator wait locally? | A single blocking pulse stays idle until the specified timeout. A second pulse with a five-second limit wakes on the real stop receipt, with the new ledger digest. The timeout leaves ownership and state unchanged. |
| Can an omitted edit escape handoff? | The CLI rejects an unlisted staged stylesheet before core review and an extra untracked file at completion. Pre-existing personal work and concurrent edits remain intact. A separate Git check catches a changed index behind unchanged working bytes, a rename and a commit. |

The observations cover the packaged CLI and real temporary workspaces.
They do not establish agent compliance, savings in billed credits or the
ability to infer missing behavior dimensions from arbitrary source code.

## Cost replay and remaining experiment

The anonymized Standard-rate fixture in `tests/test_aim_usage.py` retains
aggregate counters for four sessions across three roles. It reproduces 50,853,495 tokens
and an estimate of 284.49 credits for the observed work. The reader also
reproduced that estimate on eight measured turns from four scoped host
exports. Three additional initialization turns had no separate counters.
The estimate excludes image generation. Billing and speed mode are unknown.
Use an explicit tariff for each experiment. The illustrative budgets in
the test convey no spending authority.

To test the effect on actual coordination, freeze a new non-production task
with coupled behavior, independent work and an interruption. Keep model
pairs, reasoning, host capacity, starting context, checks and resource limits
equal. Compare usage before the first productive action, coordinator turns,
total usage through an equivalent completed outcome, rework, wall time and
independently observed defects. Then change only the authorized coordinator
model. The hypotheses of halving startup spend and coordination turns remain
open. The interrupted historical run cannot establish a completed-project cost.

## Recheck the handoff and the actual result

The original comparison above stays separate from the following fault
injection. Pass an extracted preview to run both from the repository root
with `BASE` set as above.

```sh
preview=$(python3 -B experiments/aim54-coordination/build_candidate.py)
python3 -B experiments/aim54-coordination/compare.py "$BASE" --package "$preview/agile-iteration-method" --exercise
```

The extra journey reopens the request and the selected delivery in new
CLI processes. A simulated `gpt-6-luna` selection must return the same
five paired price checks at scheduling, dispatch, start and resumption.
A one-cent rounding fault passes the original 248 and 249 checks but
fails the first local step. After correcting the fault the harness uses
the actual steps to measure ten persisted totals with a second process.
It submits only six and expects the other four back at the same writer. The
failed submission must leave the ledger untouched. After all ten pass,
the independent fixture reviews, validation and the owner question proceed.
The owner decision stays open. The byte sizes describe the transferred
arguments and the local ledger. They do not measure tokens or billing.

The packaged behavior tests also reopen a printed receipt with an
incorrect total of 100. The screen already shows 80. Switching channels
after a log substitution or a cosmetic edit must fail. Correcting the
print result to 80 under the original conditions must pass.

## Local 5.4.0-rc.6 preview

From the repository root, run the following to build a separate portable
skill and zip file in a new output directory. The preview uses an isolated
copy of the package sources with its own VERSION. The published version,
global skill, active projects and running UI stay unchanged.

```sh
preview=$(python3 -B experiments/aim54-coordination/build_candidate.py)
python3 -B "$preview/agile-iteration-method/scripts/aim_orchestrate.py" sizing \
  --input experiments/aim54-coordination/sizing.json
```

This example keeps editing and replay together and compares one checkpoint
with three. Its empty history should produce no preference. See the
[comparison protocol](../../docs/workflow/model-pools.md#compare-checkpoints-for-one-writer)
for recording paired attempts. Vary only checkpoints first. For the next
model keep the original task, effort where supported, checks, independent
review and resources fixed. Compare integrated passes, critical errors,
rework, elapsed time and total cost per success. Preserve failed attempts.
Only use 4, 16, 40 or 80 steps when there are enough independently checkable
groups. These counts are experimental choices. No optimal size has been
established for Luna or any other model.

## Blind contact and motion review

The [frozen review comparison](blind-review.md) tests the reviewers against
the same unchanged implementation. It is separate from the synthetic
coordination exercise. Reproduce the model advice from the repository root.

```sh
preview=$(python3 -B experiments/aim54-coordination/build_candidate.py)
python3 -B "$preview/agile-iteration-method/scripts/aim_orchestrate.py" choose \
  --input experiments/aim54-coordination/review-choice.json
```

This example gives advisory choices and does not start a worker. Its example
pool and capabilities have to be replaced with actual permissions and live
settings for a real session.
