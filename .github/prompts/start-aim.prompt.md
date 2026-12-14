---
mode: aim
---

## Start from an outcome

For `/aim start "<desired outcome>"` and equivalent natural language, run the
trusted `scripts/aim_route.py --repo <target>` before setup or product edits.
Pass `--managed` for requested Native, Strict/Auto gates, Loop, Stories, board or graph
work or when coordinated ownership is required. Use `docs/workflow/direct-delivery.md`
on `direct` and the selected contract for Native, legacy or an observed exception.
Resolve routing errors before work. Infer the workflow from the requested
outcome and ownership. A request to choose each next increment from feedback
uses the managed Loop policy. On either route, use `aim_engineering.py focus`
for unfamiliar code or new risks. Keep routine process labels internal.

For a new Native plan use `docs/workflow/user-stories.md`. Perform applicable
calibration and skill configuration in `docs/workflow/skill-command-runtime.md`
within the same start. Bind the approved selection before product edits.

## Legacy Epic and Portfolio compatibility

The following rules apply only to an explicitly addressed existing Epic
workspace, `EPIC:` start or legacy `PORTFOLIO` run.


Resume the preserved legacy AIM runtime in this repository.

Before reading major docs, check `.aim/state.json`.
If an incomplete Epic exists, resume that checkpoint instead of rebuilding context or starting over.
If `aim.profile.yaml` exists, read it next as the shared baseline.
If Personal AIM hints exist at `~/.aim/repo-awareness/<repo-fingerprint>/hints.yaml`, apply compatible hints after the shared profile.
Use profile facts to choose locality, commands, short authoritative docs, risk zones, freshness triggers, and context to avoid before broader docs.

If no Epic is provided yet:
- ask for an intent in ordinary language, or offer `/aim start "PORTFOLIO" mode:auto`
  when the user wants one approved run over the visible AIM UI Backlog
- default to `Mode: Strict`
- suggest `Cost profile: Cost Control` for ordinary low-risk work
- mention that `Deep` is available for trust, data, deployment, migration, security, or API risk
- use `.aim/epic.md` for active Epic state when AIM starts or resumes

If Epic is provided:
- select the `aim` agent flow
- preserve the AIM runtime contract from `docs/workflow/agile-iteration-method.md`
- load Personal and Team profiles before broader docs when present
- load only the additional context needed for the current state, command, cost profile, and risk
- report profile conflicts that affect the work
- ensure PO owns Epic definition at Gate A
- ensure TDO owns Done Increment spec at Gate B
- retain canonical roles in the recorded state
- apply `Standard` if no cost profile is provided, and suggest `Cost Control` when the work is ordinary and low risk
- resume an incomplete Epic with its persisted cost profile; for a genuinely
  new Epic select cost afresh and never inherit an `epic_complete` profile
- read canonical `stateSchemaVersion: "1.0"`; use a read-only in-memory
  normalization for documented legacy state and stop on conflicts or
  unsupported versions
- keep supplier model/reasoning effort independent from AIM cost profile
- run `/aim start "..."`
- remind me that approvals are meaningful at Gate A, B, and E

If `PORTFOLIO` with `mode:auto` is provided, preview an immutable ordered
Backlog snapshot and require one bounded user mandate. Then keep the main AIM
thread as sole orchestrator, run one included Epic at a time through the full
role/Gate loop, and checkpoint only through trusted
`scripts/aim_portfolio_run.py`. Record delegated approvals with mandate
provenance. After review, validation, and Gate E, separately record mandate-
authorized Epic closure, preserve its workspace, evidence, Backlog link, and
UI catalog entry, then complete it. Select the next candidate only as
`activation_pending`; keep it Planned until workspace, state, and
`runtimeIncrementId` validate, then advance the matching checkpoint without
another user message. Resume pending activation deterministically and fail
closed on missing or mismatched runtime relations. Pause on scope expansion,
unsafe effects, ambiguous evidence, failed validation, concurrency conflict,
user stop/change, or malformed/stale state; `/aim continue` must revalidate
before resuming. Gate E accepts the Increment only.
