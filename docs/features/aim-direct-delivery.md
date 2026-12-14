# Why bounded work starts with Direct

The Luna report (`experiments/luna-sokoban/RESULTS-2026-12-13.md`)
identifies a mismatch between what AIM 4.9 recorded and what survived a change.
Across three runs, its initial product median was 95/100. Its median code score
after the follow-up was 64, versus 82 for each of the two comparison skills.
All six of their products contained meaningful automated suites. None of the
three AIM products did. The study could score only three of twelve final
products across all methods, so it cannot establish a final product ranking.

| Observation | Method change |
| --- | --- |
| Two authors started implementation before establishing a Native delivery. The third built an initially strong product and still left its delivery open. | Select the route before the first product edit. For one bounded outcome, one author can use the request, actual product and retained tests. Use Native when the work needs a board, recorded decisions or coordinated ownership. |
| AIM allowed a one-time observation to stand in for protection against the next change. State transitions and stored data exposed the difference. | Keep an executable regression for consequential changed behavior and check the real consumer. On follow-up, use old data and rerun the previous check. Distinguish an observed defect from an untested requirement. |
| Reviewers found concentrated mutable state. In one AIM product two views appeared together and replay became unavailable after undo. The cause of the replay failure remains uncertain. | Give each rule one owner. Separate saved results from transient state by lifetime. Exercise a later action, reopen stored data and inspect the rendered controls after changing views. |
| Native rejected changed source correctly. Its continuation could omit a failed review or recommend a new start while the old attempt still occupied the slot. | Reconcile the actual attempt, then refresh affected prerequisites and independent review in the same delivery. Keep its receipts, scope and remaining budget. |

## What changed after the second evaluation

Astra 6.3 reassessed all 15 final products in the second study. Among the
three new Direct builds, two retained executable tests. All three could
present a result for the wrong input as successful. One check refreshed the
state through navigation before examining it. The original studies used
different judges. Compare methods within the same assessment.

The revised [Direct guide](../workflow/direct-delivery.md) starts consequential
logic with a test that distinguishes nearby cases. A shared implementation
owns the decision. For results that can go stale, check the immediate effect
of an edit while the result is in use, then check recovery. In a modal,
actually activate a control by keyboard and verify protected state. Native
applies these checks in its existing engineering and review steps.

The follow-up analysis and a browser reproduction are under
`experiments/aim-followup/`. These revisions were made after scoring.
The evaluation cannot establish their effect on the next product.

## What changed after RC2

The [RC2 analysis](../../experiments/aim5-rc2/ANALYS-2026-12-13.md) found
that all three Direct builds saved progress correctly in a browser probe.
Their 20 retained tests still passed when that write was removed in copies.
Two products also credited progress to the wrong item.

The RC3 candidate starts consequential behavior in the project's test file.
Exercise the path that relates the items. Make competing values different.
Read the effect and protected data before any edit can recreate the expected
state. When a result can change on unchanged input, replace it during use
and check the immediate effect and recovery. Native applies these checks in
its existing engineering and review steps. An [optional comparison tool](../workflow/engineering-delivery.md#test-one-isolated-fault)
runs a trusted test in disposable copies. Its output needs human or agent
inspection.

A small Luna exercise exposed two more gaps. One working CLI left no tests.
After the launcher explicitly started in a test file, a new build kept a
working suite. Its follow-up overwrote a newly created value before checking
it. A fresh implementation of just that change with revised guidance checked
distinct versions on disk before editing. A rejection test still combined two
invalid conditions. Separating them caught an unprotected overwrite in a
disposable copy. The [exercise notes](../../experiments/aim5-rc3/KONTROLL-2026-12-13.md)
separate builder results from the coordinator's correction. These observations
do not establish comparative quality or reliability.

## Follow-up to the single RC3 trial

In the [RC3 review](../../experiments/aim5-rc3/RESULTS-2026-12-13.md), the
saved revision changed while the open view still used the old layout. The
next action credited the shared identifier. The updated guidance keeps the
original view open and checks the first write through a separate reader.

A [regression test](../../tests/test_aim_challenge.py) uses a draft editor.
Reopening before publishing masks a stale draft. Reading only after publish
masks a lost save because publishing autosaves. Checking the first write
independently and then publishing from the open editor catches both faults.

The optional source inspection command located a 1,799-character validation
line in the trial. It reports line numbers and lengths for manual review.
The original assessment still describes the frozen RC3 build.

## Which parts of the method help a decision?

The single trial changed several things at once. It cannot isolate the effect
of shorter prompts, early tests, removing role announcements or model variance.
Keep the independent review and decision records that support accountability.
Omit routine role headers. Both routes can use the same small selection of
[engineering checks](../workflow/engineering-delivery.md#choose-checks-for-the-current-risk).

The [selection tests](../../tests/test_aim_focus.py) compare nearby situations.
An edit to the Board verification script finds its project skill and tests.
A change to the Python selector omits that UI skill. An explicit technical
query can return one relevant check. Incidental overlap should return none.
An older lesson can still be tested. The age flag measures time since edit,
not a measured decay rate.

On 2026-12-13 the packaged lookup for `scripts/aim_quality/localities.py`
selected `tests/test_aim_focus.py` among three test files. All eight tests
in that file passed. In a disposable copy, removing support for a single
`path` from both source and package made four fail. The first specific
symptom was a missing code area even though its test paths still existed.
This tests the selector and its regressions together. It does not show
that a future agent will choose or run the suggested test.

In a future authorized trial, distinguish a helper being called, a check
changing the implementation or test, and that check exposing a defect.
Use existing traces, source and assertions. A missing trace leaves application
unknown. Keep product score, code score, coverage and elapsed time separate.
These checks establish selection behavior only.

## Checks on the source change

A short fresh-project exercise used the packaged skill to build a local
reading-list CLI, then add a rename command against the original database.
The author preserved the read status through a rename and left both titles
intact on a naming conflict. Both tests passed on the delivered code. In an
isolated copy, clearing the read flag during rename caused the new regression
to fail while the original persistence test still passed.

The router and Native continuation have [CLI routing tests](../../tests/test_aim_route.py)
and [recovery tests](../../tests/test_aim_core_continuation.py). On the frozen
`run-03` workspace a read-only continuation preview read the original request
once instead of three times and returned the same context digest. A separate
two-activity failure fixture returned 5,474 bytes with `--receipt` and 16,841
with `--compact`. Both identified the failed activity and the same eligible
retry. [Replay after deferral](../../tests/test_aim_deferral.py) checks that a
new active plan cannot take the original operation's place in the receipt.

These are checks of specific behavior. Revisit the
default if ordinary follow-ups reveal lost requirements, regressions that the
retained checks miss, or coordination work that should have started in Native.
