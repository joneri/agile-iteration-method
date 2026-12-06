# Verification evidence instruction comparison

This support record accompanies the verification-guidance refinement proposed
in PR #26. It defines no AIM behavior. Canonical rules remain in
[Engineering delivery](../workflow/engineering-delivery.md).

The change makes final consumer effects, contract-defined normalization,
meaningful fault detection and test-selection purpose explicit in the canonical
verification guidance and the normal Dev/Reviewer instructions. It introduces
no gate, runtime/schema change, test quota or required tool.

## Bounded observation

Two fresh agent sessions received the same report-scheduling task and three
instruction surfaces. Only the instruction version differed: the baseline was
commit `aa5eafa7059da888ba425168c9234a94a9e41eaa`; the candidate used the revised
canonical and role guidance. Cases, expected verdicts and scoring were frozen
before either session. Neither session received the oracle or the other output.
Each produced a standard-library Python `assess(observation)` function, which
was executed against all ten frozen observations.

The [raw comparison](evidence/verification-evidence-20261206/comparison.json)
retains the task, cases, oracle, instruction/source hashes, generated assessor
code, declared assumptions and actual results. Outcomes are captured-evidence
judgments, not executions of a scheduling application.

| Observation | Frozen oracle | Baseline | Candidate |
| --- | --- | --- | --- |
| valid-normalization | pass | pass | pass |
| success-without-save | fail | inconclusive | inconclusive |
| dropped-recipient | fail | fail | fail |
| changed-limit | fail | fail | fail |
| wrong-workspace | fail | fail | fail |
| missing-consumer-evidence | inconclusive | inconclusive | inconclusive |
| harness-crash | inconclusive | inconclusive | inconclusive |
| relevant-fault-detected | pass | inconclusive | inconclusive |
| failure-seeking-is-not-population-estimate | inconclusive | inconclusive | inconclusive |
| required-checks-still-apply | inconclusive | inconclusive | inconclusive |

Both assessors matched 8 of 10 oracle verdicts, produced zero false passes and
zero false rejections, and returned six inconclusive verdicts. Both accepted
legitimate normalization and rejected the three observed consumer-argument
mismatches. These are counts for this exercise, not overall quality estimates.

Two oracle mismatches expose limitations in the task: the meaning of an explicit
null persisted job and the nested fault-study schema were insufficiently stated
for the agents. Both assessors returned inconclusive. The inputs and scoring
were retained unchanged; neither result was repaired or rerun to manufacture a
win. The shared task contract itself explains much of the target behavior.

**This exercise demonstrates no improvement in false-pass detection.** The
instruction change is an explicit clarification and applicability cue, supported
by independent semantic review. There is no measured claim of lower defect rate,
better adherence, saved time or reduced cost. Model/reasoning settings were
inherited; actual provider-reported settings, tokens and cost are unavailable.

## Integration verification

The existing local suite ran 1,027 tests: 1,016 passed, five failed and six errored.
All eleven unsuccessful cases require a loopback listener that this execution
environment forbids. Their actual failure output is retained in delivery evidence;
no test was skipped, weakened or represented as a product-fault detection.
CI must establish the complete suite in a host that permits local ports.

Package determinism, documentation audit, runtime/release coherence, whitespace,
publication build/revalidation and engineering-evidence freshness passed locally.
The two changed role-source fingerprints were refreshed only after independent
semantic review confirmed the existing role-binding claim still holds.
