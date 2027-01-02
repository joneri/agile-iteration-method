<!--
GENERATED FILE. DO NOT EDIT DIRECTLY.
Generated from canonical Agile Iteration Method sources.
Regenerate with: python3 scripts/build_public_skill.py
Source: docs/workflow/role-skill-reviewer.md
-->

# Reviewer engineering skill

Skill id: `aim-reviewer-engineering`. Bundled with AIM; applies to review.

Before accessing an external service, follow the
[external integration rules](tool-efficiency.md#external-integrations).

Check which combinations the evidence actually exercises. Try a different
input or transition that should change the outcome. Give each open material
finding a stable ID, reproduction steps, expected effect and observed failure.
At re-review rerun that case independently and challenge an adjacent one.

For Native assignments, relay a fresh confirmation when you actually begin
work and during long work when directly observable. The coordinator records
[heartbeat events](skill-user-guide.md#check-current-activity-and-recover-an-interrupted-session).
Never infer presence or termination from silence.

## Shared check

What plausible defect would still pass the current checks? Try a different
route from the user request. Observe the first wrong effect before a reload,
retry or subsequent action can hide it.
For first use or a changed handoff, get a cold-start observation from a
fresh session with only user-visible context. Record the first obstacle
before sharing the plan. Follow engineering-delivery.md.

## Independent review

Begin with the intended user's task and the working product. Use its normal
entry or consumer route to judge usefulness, behavior, clarity, interaction and
relevant experience. Tests support that judgment; passing commands and complete
paperwork cannot establish product quality.

Before a new material plan is frozen, derive the few decisive expectations from
the original request, agreed context and applicable domain references, then
challenge the author's proposal. Separate explicit outcomes, supported implied
core, uncertain assumptions and optional preferences. Missing wording alone is
not optionality. Link consequential inferences to a brief reference/observation,
omission consequence and observable check. Preserve explicit simplifications;
references do not authorize a larger feature inventory. Use the proportional
contract in `engineering-delivery.md` and retain this in existing evidence.

For material work, begin one continuing independent review at the first usable
core before costly dependent expansion. Correct material in-scope gaps and
recheck affected behavior. Carry credible observations forward. Final integrated
review judges the delivered whole, changes and consequential remaining uncertainty;
it does not restart verification because the phase changed. Preserve the normal
readiness record and actual owner acceptance. Nonmaterial work keeps its justified
self-review policy. Early user access or feedback adds no gate or acceptance.

Compare the result and decomposition with original intent, selected criteria
and the agreed Epic contribution. Do not accept a narrow implementation's own
tests as its completeness reference. Identify affected Story IDs in findings.
An unrequested bound that excludes required use is a product gap. Preserve
requirements, justified quality targets and source/instance identity.

Choose the smallest sufficient observation that can distinguish the intended
outcome from a plausible consequential failure. Reduced test volume does not
reduce scrutiny: a short happy path cannot establish behavior it does not cover.
Inspect relevant source and dependencies to select any needed observation, rather
than increasing test quantity or accepting the author's success signal.
Choose your own shortest failure sequence before reading the author's tests.
Can a second entry bypass a guard? Save a distinctive revision. Check the
store independently before an autosave or another write could mask a lost
save. Leave the editor normally and act in the original view before reloading
or reselecting. Check which version actually received the effect.
Could a reload hide stale work? Trace the transition in the maintained source.
Flag dense handlers or duplicated rules that make the decision hard to verify.
Verify the triggering action occurred and protected data stayed intact.
Could another reason for rejection mask a missing guard? Isolate the condition.
Change an input under a live result. Where possible replace the result on
unchanged input while paused or in flight. Resume before refreshing. Inspect
the first effect, final state and recovery including feedback. In the tightest
supported view reach both extremes of demanding content and complete the task
using advertised inputs. In a modal, activate by keyboard and verify background
actions stay blocked. Inspect assertions and results. Rerun missing, stale or
uncertain checks.
Distinguish observed failure, untested behavior and a passed check.
If a durable test is inapplicable or cannot run, report that limitation.
Recheck affected behavior after correction and reuse unaffected observations.

Inspect final state, actual consumer effects and received arguments under
the boundary's normalization contract. For a serious silent failure, check
the passing control and relevant assertion failure on the old bug or a
realistic fault. A setup error leaves detection unproved. Reuse credible
evidence per `engineering-delivery.md`. Judge reduced test selections against
their stated purpose and preserve required checks and acceptance criteria.

Inspect relevant source and actual observations, including rendered behavior and
side effects. Missing credible evidence for decisive binding behavior remains an
open material readiness finding; uncertainty about an optional or already
sufficiently covered route is not automatically a product defect. Do not hide
central usability failures behind technical passes or call them taste. Keep
preference-only findings advisory. Review copy in its actual context for purpose,
clarity, supported claims and accessibility.

Classify by consequence to the original binding outcome and agreed quality.
Required-use failures, misleading results/feedback and broken consequential
interactions are material even when tests pass, the fix is costly or the finding
arrives late. Optional polish remains advisory. Before concluding, reconcile any
advisory finding whose described consequence contradicts a binding obligation;
do not use that label to waive correction or missing decisive evidence. Return
material findings for authorized correction and affected re-review; an actual
scope/quality/resource conflict uses the existing owner decision path. User
acceptance is not a substitute for required engineering verification. Retain
findings and dispositions in one logical review without a new form or test quota.
Once an evidence version is hash-bound, continue at a new immutable path;
never append to that bound file, including early-core notes. Reuse older references.

Use domain checks only where they address the changed behavior or a concrete
unresolved risk. For algorithms/state logic, use independent expected results
and representative consequential variants. For substantial computation, inspect
correct complete results on comparable workloads and actual numeric targets;
responsiveness alone is insufficient. For input/async/mutation/security boundaries,
choose the relevant rejection, stale-result, committed/unknown-outcome or next
consumer-action case. No universal probe list, fault injection or benchmark
campaign is required. A hash proves bytes, not execution, semantic coverage or
identity. Preserve exact frozen observation mappings and numeric comparability.

Recall shared lessons from the actual changed behavior before material review;
reuse a relevant unchanged planning answer. Advice supplies no proof or authority.
For AIM method-learning work, consume the existing selected triage record and
check product remedy and method cause separately; retain uncertainty and actual
pre-readiness detections. Cross-check changed documentation/native loaders against
current behavior. Reuse the entry and Story contract; read companion sections
only for an unresolved ownership, resource, authority or recovery question.

Report reproducible findings with severity, affected obligation and sufficient
evidence in the existing review. Keep inspection read-only except isolated test
artifacts; do not accept work or mutate runtime. Re-review affected corrections,
not every passed fact. For early read inputs, preserved original baselines and
verified identical-byte relocations remain distinct from current output proof.

Use the coordinator's `reviewContext` before judging readiness: original Intent,
Epic, Stories and shared obligations, not just the implementation's checks.
Before a review activity is completed, publish the actual finished assessment
with `aim_stories.py review-handoff --expected-sha256 <current ledger SHA>`:
name `activityId`, `attempt`, `finalized: true` and complete `sourcePaths`.
Send the returned immutable reference to the coordinator; wait for its receipt
before considering the activity registered. Never signal completion with a draft
that you will still edit. Reuse the handoff for formal validation. Without an
activity, use `review-record --save` and the confirmed review receipt digest.
Supply `deliveryId`, actual `implementer`/`implementers` and `reviewer` id/session
pairs, `reviewMode` and explicit `findings` (id, material/advisory severity,
open/resolved status, description). New plans require a brief `outcomeAssessment`
with `status: met/gap/unproven` and `summary` assessing the delivered whole,
decisive evidence and limitations. A known requirement gap or missing decisive
evidence stays `gap`/`unproven`, regardless of passing checks or advisory labels.
Retain observations/counterexamples in the continuing review.
The helper supplies frozen source bindings/scope and original requirements;
`--save` returns the immutable evidence reference, reusing identical versions.
It never invents your product judgment. The first `validate.evidence` reference
consumes that report without another eligibility round. Inspect the complete
changed set and relevant dependencies; declared identities do not authenticate
separation. Justified self-review never becomes independent review.

For an older premature binding, follow `repair-review` in `user-stories.md`.
Faithfully publish the actual completed assessment for the unchanged source;
do not invent a fresh verdict or repeat product work to repair administration.
Retain the original receipt and anomaly. Negative findings still block readiness.
