<!--
GENERATED FILE. DO NOT EDIT DIRECTLY.
Generated from canonical Agile Iteration Method sources.
Regenerate with: python3 scripts/build_public_skill.py
Source: docs/workflow/project-checks.md
-->

# Required project checks

A project can opt in by committing `aim.checks.json` at its root. Keep ordinary
suggestions in the project profile. AIM never turns profile entries, lessons or
prose in agent files into mandatory checks. Projects without the file have no
new setup, plan fields, reports or owner decisions.

## Declare one observable obligation

```json
{
  "version": 1,
  "checks": [
    {
      "id": "QC-PLAYBACK",
      "paths": ["src/scenes"],
      "requirement": "Review changes to a reach through contact in the normal camera.",
      "expected": {"wholeBody": "reviewed", "contact": "maintained"},
      "observation": {
        "wholeBody": {"pointer": "/wholeBody"},
        "contact": {"pointer": "/contact"}
      }
    }
  ]
}
```

Give each check a unique `QC-*` ID. Omit `paths` for a repository-wide rule.
Otherwise list literal, case-sensitive project-relative files or directories
without globs or trailing slashes. A parent or child path matches. When write
scope is unknown, consider every rule. Use a regular UTF-8 JSON file within
the existing evidence size limit. Project strings are data. No commands,
permissions or review instructions are executed from them.

## Apply the check

Direct uses matching checks in normal engineering advice. Exercise the relevant
behavior and explain any limitation in the usual result. Direct has no frozen
plan or automated readiness gate.

For new Native plans and replacements, AIM selects applicable rules from planned
write paths and freezes them in `qualityPlan.projectChecks`. The planner supplies
a normal check with the same ID, stage `delivery` or `both`, and at least the
declared expected fields and values. Use `criteria: []` for a standalone shared
check. Preserve any declared `observation` pointers. These require a raw JSON
artifact through the [existing evidence flow](user-stories.md). Omit
`observation` in the declaration to allow ordinary source-bound observations.
A missing check stops planning. An open or stale result blocks readiness.
If reviewed sources cross into another declared scope, replan to cover it.
Changing the file does not rewrite a frozen plan or accepted history.

## Exclude a rule for a specific change

When only subtitles change in the same scene, the planner can supply
`qualityPlan.projectExclusions` instead of the playback check.

```json
[{
  "id": "QC-PLAYBACK",
  "path": "src/scenes/kitchen.ts",
  "change": "Correct the spelling of a Swedish caption.",
  "reason": "The caption string is independent of pose tracks and contact timing."
}]
```

Challenge each exception in the existing independent review. Compare the
original request with the actual change and reviewed sources. For a met
delivery, include a separate observation for each exception in
`outcomeAssessment.projectExclusions` in the same review record.

```json
[{
  "id": "QC-PLAYBACK",
  "path": "src/scenes/kitchen.ts",
  "observation": "The diff changes only the caption literal. I checked that the pose and timing inputs are identical."
}]
```

For a disputed exception, record the gap and correct the plan through the
existing owner decision path. AIM checks coverage, source bindings and declared
independence. Only a reviewer can judge whether the evidence demonstrates the
required behavior. Owner acceptance remains separate.
