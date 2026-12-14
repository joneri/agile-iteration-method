# AIM Profile Source Summary

## Purpose

Use the smallest relevant area, skill and check for the current decision.
Keep routine profile details in the validator. Mention a conflict, missing
capability or meaningful change of plan in ordinary language. Provide the
diagnostic details when requested.

## Inspecting a selection

From the repository root, an authorized run of
`python3 scripts/validate_aim_runtime.py .` reports the current sources,
readiness, Personal and Team layering, suggested locality, checks and
expansion reasons. The summary describes the available context. It cannot
establish which files an agent actually read or how much time it saved.

For a specific change, use the [targeted lookup](engineering-delivery.md#choose-checks-for-the-current-risk).
Check the proposed test against current files. Broaden the search if a
dependency or risk crosses that area. Keep evidence of the resulting decision
with the work. No separate report or approval is needed.

## Missing or stale information

If a profile is unavailable, inspect the affected files and nearby tests.
Follow the selected workflow's existing preparation and storage permissions.
Where a profile conflicts with current evidence, recheck the affected fact
and explain any unresolved consequence. Profile metadata cannot change AIM
policy, runtime state, ownership, approval or escalation.

## Change log

- 2026-12-13. Kept profile diagnostics available on demand and removed routine startup reporting.
- 2026-06-05: Added validator-emitted profile-source summary behavior for actual Personal and Team profile sources.
- 2026-06-05: Initial compact profile-source summary shape.
