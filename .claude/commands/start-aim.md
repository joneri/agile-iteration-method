# Start AIM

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


Use this command to start a new AIM loop in Claude Code for this repository.
Map it to `/aim start "EPIC: ..."` from
`docs/workflow/adapter-command-contract.md`.

In Claude, AIM is **skill-led** through `.claude/skills/aim/SKILL.md`. These
`.claude/commands/` entrypoints remain supported compatibility routes.
`.claude/agents/` helpers are internal and are not the primary surface. The
canonical cross-adapter entry model is
`docs/workflow/adapter-entry-model.md`.
Command intent and fallback semantics come from
`docs/workflow/adapter-command-contract.md`.

Before starting:
- load `docs/workflow/agile-iteration-method.md`
- load `.aim/state.json` when present
- load `aim.profile.yaml` when present
- apply compatible Personal hints from `~/.aim/repo-awareness/<repo-fingerprint>/hints.yaml`
- load `docs/workflow/repo-awareness.md` when repo-awareness or adapter loading needs clarification
- preserve `.aim` as the official AIM runtime workspace

Expected input:
- `EPIC: <desired outcome>`
- `PORTFOLIO` with `Mode: Auto` to preview and authorize one immutable AIM UI Backlog snapshot
- `Mode: Strict` or `Mode: Auto`
- `Cost profile: Standard`, `Cost profile: Cost Control`, or `Cost profile: Deep` when resource use matters

Command behavior:
- before any genuinely new Epic write, inspect `.aim/ui-portfolio.json`; when
  present, use trusted packaged `scripts/aim_start.py` preview and
  digest-matched apply to create a dedicated registered
  `.aim/portfolio/<EPIC-ID>/`, reserve a canonical `DI-*`, and verify AIM UI
  projection before reporting Gate A ready. Fail closed without root state or
  partial workspace on invalid, stale, colliding, escaped, or symlinked state;
  diagnose existing orphaned/legacy checkpoints read-only
- for `PORTFOLIO` plus Auto, preview the ordered Backlog, require one bounded
  user mandate, and then run included Epics sequentially through the complete
  AIM loop; after Gate E, separately record mandate-authorized Epic closure,
  preserve its workspace, evidence, Backlog runtime link, and UI catalog entry,
  then complete the active candidate. Select the next candidate only as
  `activation_pending`; keep it Planned until its workspace, state, and
  `runtimeIncrementId` validate, then advance the matching checkpoint without
  another user message. Resume that boundary deterministically and fail closed
  on missing or mismatched runtime relations; checkpoint via trusted
  `scripts/aim_portfolio_run.py` and pause on scope, trust, validation, safety,
  concurrency, user-stop, or stale-state risk. Gate E accepts the Increment only
- if `.aim/state.json` describes an incomplete Epic, resume it instead of silently starting a parallel Epic
- resume its persisted cost profile; when no incomplete Epic exists, select a
  fresh cost profile and never inherit one from `epic_complete`
- use `stateSchemaVersion: "1.0"`; normalize supported legacy aliases read-only
  and stop on conflicts or unsupported versions
- keep model/reasoning effort independent from AIM cost profile
- otherwise initialize a new Epic at Gate A
- keep canonical role order:
  - `PO -> TDO -> Dev -> Reviewer -> TDO -> PO`
- keep canonical workflow docs authoritative
- keep Claude helper files secondary to canonical workflow docs and `aim.profile.yaml`
- keep the main AIM thread as the only owner of `.aim/state.json`, gate progression, and acceptance
- map repo-awareness verification Epics to `docs/workflow/repo-awareness-calibration.md`

Safe fallback:
- if command-file routing is unavailable in the current Claude Code environment, use the explicit start prompt:

```text
EPIC: <desired outcome>
Mode: Strict
Cost profile: Cost Control
```

or:

```text
EPIC: <desired outcome>
Mode: Auto
Cost profile: Standard
```

Whole-Backlog form:

```text
/aim start "PORTFOLIO" mode:auto
```
