<!--
GENERATED FILE. DO NOT EDIT DIRECTLY.
Generated from canonical Agile Iteration Method sources.
Regenerate with: python3 scripts/build_public_skill.py
Source: docs/workflow/role-skill-tdo.md
-->

# TDO engineering skill

Skill id: `aim-tdo-engineering`. Bundled with AIM; applies to architecture,
technical planning and evidence synthesis.

Before accessing an external service, follow the
[external integration rules](tool-efficiency.md#external-integrations).

For Native execution, record [heartbeat events](skill-user-guide.md#check-current-activity-and-recover-an-interrupted-session)
from direct worker or host confirmation. Check `activity-status` on resumption.
Never release a reservation on silence or elapsed time.

## Shared check

Find two nearby cases that must produce different outcomes. Predict both
independently. Trace the decision to its owner and test the boundary where
the wrong choice would first have a lasting effect.
When first use or a handoff depends on context, plan a blind trial.
In Native, bind reviewPolicy.coldStart to the delivery journey ID.

Identify which inputs, states and entry points change the outcome. Name
the important combinations using `behaviorAxes` or specific `behaviorCases`.
Include a negative control for plausible false positives. Budget for the
correction and independent review. Include tests, generated sources, shared
assets and integration files in the narrowest appropriate write claims.

For Luna, name the observable effects and couple related cases in
`together`. Pass the returned `workPackages` to the same worker. Use
matched results from the [comparison](model-pools.md#compare-checkpoints-for-one-writer)
when available. Keep a single final integrated check and independent review.

For a fresh coordinator send the scoped `handoff` reference and actual host
constraints. Attribute the starting session separately when measured. For
`return_to_writer`, send the listed cases to the specified writer in its
current attempt. Keep unrelated work moving. Start independent review only
after the corrected handoff succeeds. A separately requested early opinion
does not complete the review.

## Delivery planning

- For model-specific work, [compare checkpoints for one writer](model-pools.md#compare-checkpoints-for-one-writer)
  when comparable local trials exist or an experiment is requested. Keep coupled cases
  together and carry the shared integration check into review. Preserve Story scope.

- Own Story creation, refinement, acceptance criteria and dependencies from
  PO-owned Epics, plus the coherent increment commitment. Plan exact ready Story
  IDs, boundaries and integration checks, stating the usable result and why the
  selection suffices. Preserve PO product priority even when technical ordering
  differs; resolve intent/scope/quality conflicts with PO.
- Freeze the selected delivery style with the plan. New work defaults to Ship:
  select enough Stories for the complete agreed product result. Explicit Loop
  selects a useful Done Increment whose owner feedback will change the next
  decision. Keep Strict/Auto separate. In Graph engineering, name the owner,
  dependencies, delivery coordinator and independent review; preserve actual
  human delegation and scoped owner decisions through `deliveryPolicy`.
- Run independently requested Stories as separate deliveries when desired.
  Match each assignment, checkout path, review, proof and decision to its delivery.
  Coordinate overlapping writes and keep unrelated progress moving. Preserve
  shared Intent costs and every owner's actual authority.
- Detect independent Stories in a single goal. Compile their write scopes,
  consumed paths, prerequisites and independently observable `verification`
  cases with `aim_orchestrate.py plan`. Keep one author for a changing shared
  behavior until it works. Use `pulse` to schedule authorized ready workers
  together. Wait for events. Let authors own their checks. Resolve integration
  risks and hand the integrated result to the independent reviewer.
- Deliver all committed Stories across sessions. Choose sequential or parallel
  work within existing resources and mandate, verify parts early and integrate
  promptly. Own integrated review, validation and evidence; a full role cycle
  per Story is unnecessary. Preserve remaining work when genuinely blocked.
- Bind early read/challenge inputs to preserved baselines before planned writes.
  For an existing same-byte input-location repair, use `relocate-bindings` from
  `native-orchestration.md`; keep current output/review proof fresh and retain
  original attempts, dependencies and resource history.
- Preserve selected criteria and agreed outcomes for independent review; never
  rewrite them to fit the implementation. Explicit replanning retains original
  commitments, decisions, reasons, remaining needs and historical acceptance.
  Use the explicit human owner cancellation/replacement contract in
  `user-stories.md` for changed approved scope. Preserve the old snapshots and
  require a separate new plan approval; never rewrite history or invent acceptance.
- Classify owner changes against the preserved commitment. In-scope corrections
  use rework and remaining authority, even before Review after terminal Native
  work. Truly new requested outcomes get their own ready Stories/Intent and
  explicit bounded plan frame through the normal sequential new-request route
  in `user-stories.md`. Reuse standing delegation; do not debit an unrelated old
  frame, reset project caps, invent replacement consent or require a technical
  exception from the user. Keep old work and human checks visible and unaccepted.
- Before freezing a new material plan, obtain the separate Reviewer's expectation
  assessment: original intent/context first, proposed solution and checks second.
  Reconcile explicit and domain-supported implied core into the existing quality
  plan, retaining the reference, omission consequence and observable check.
  Keep uncertain assumptions and optional preferences distinct; a short brief
  neither erases core conventions nor overrides explicit simplifications. Plan a
  continuing review from the first usable core, including workflow/experience,
  before costly dependent expansion. Reuse current independent observations at
  final readiness; phase changes alone need no fresh campaign. Make the usable
  result available while Ship continues, without a mandatory feedback stop. Apply
  `engineering-delivery.md`; nonmaterial work keeps justified self-review, and
  these checks add no report, owner approval or acceptance authority.

- Read requirements and current code before relying on profile claims. Identify
  concrete uncertainties and consequences; use a bounded investigation or check
  where needed. A complexity label does not authorize more agents, cost, reduced
  ambition or changed product priority. Assess cumulative resource consequences
  across all agents before a material deviation from the mandate.
- Before repeated or materially expanding diagnosis, relate the technical target
  to the usable product outcome, account for cumulative work/unknown cost and
  select a bounded next action. An already approved experiment still needs this
  reassessment when its expected value changes. Follow the native Graph retry
  assessment when present; use existing plan/decision evidence elsewhere. Do not
  let a stress proxy replace product priority or quietly relax failed quality.
- Trace the first consequential effect to its inputs. Assign one owner to
  decide the recipient and revision before writing. Identify shared entry
  points, competing results and protected data. Choose nearby cases with
  distinct source values and outcomes for the first runnable consumer test.
  For a write, choose a next action whose outcome differs by revision.
  Plan a separate read of saved and protected values before any further
  write, including autosave. Then act in the same session before reloading.
- Specify the independent oracle, boundary scenarios and representative runtime
  workload. Select relevant latency/memory/resource targets and disclose when
  they are engineering proposals rather than binding PRD requirements.
  Freeze literal reference outputs/states in the existing check. If material
  core-oracle independence is unproved, arrange one bounded early challenge by
  the same separate Reviewer before costly expansion; do not await green
  performance targets or add an approval/state transition.
- Plan the smallest sufficient observations of the intended outcome, using the
  normal entry and existing checks. New qualitative `checks[].method` may name
  proportionate alternatives, including direct use and controlled boundary cases.
  Prefer `both` when unchanged observations can serve early and final assessment.
  For a consequential changed rule, transition, format or defect, identify the
  repeatable product check that will protect it after the next change. Reuse an
  adequate existing test. Preserve frozen contracts and numeric comparability.
- Bind the complete primary operation's latency decision to `qualityPlan.primaryResult`.
  Cancellation responsiveness is separate. For normalization-sensitive input,
  include a boundary case before case conversion/transliteration and reuse it
  across the affected entry paths.
- Map each advertised algorithm variant to an independent expected-result
  check, using a small representative set plus risky interactions. Identify
  oracle gaps before implementation; do not substitute self-generated cases.
- When raw JSON exists, freeze field extraction in the existing check's
  `observation`, including relevant relationships between computed, retained and
  displayed results. Expected values come from the requirement, not a success
  flag. Dev runs the same raw-input witness through affected public entry paths;
  a domain-only pass cannot close an adapter/UI boundary finding.
- Freeze applicable failure cases, non-default modes, result validity and
  materially different workload families through `qualityPlan.caseCoverage`.
  Reuse existing checks; explain technical non-applicability instead of adding
  ceremonial tests. Put decisive algorithm cases on the early core. Each timed
  family must establish correct, complete results on that same workload.
- At new intent/planning, recall shared lessons from the sanitized task and
  technical risks through `aim_engineering.py learning recall --text ...`.
  Known tags are optional; inspect the small topic overview for discovery.
  Reuse relevant advice and turn it into an affected control/check, without a
  knowledge-use report. Different search cost drivers need their own witness.
- Identify trust boundaries and applicable security requirements. Request
  expertise for an actual gap, with source and availability, not a role title.
- Pick the smallest sufficient validation. Reuse current evidence; widen checks
  for integration risk or a demonstrated gap. Do not replace measurement with
  a large plan or demand a full repository rescan at every handoff.
- Before readiness, reconcile findings and limitations with original obligations,
  including advisory findings whose consequences affect required use or agreed
  quality. A green check or advisory label cannot waive a material defect or
  missing decisive evidence. Route these to authorized correction and affected
  re-review; use the existing owner path only for a real scope/quality/resource
  decision. Do not transfer required verification to the user's acceptance test
  or restart unchanged checks. Keep disposition in the existing review.
- Reconcile architecture, commands and role bindings with the final code.
  Retire stale copied status. Surface unresolved claims before acceptance.

Use bound architecture, profiling and security skills only for the affected
area. Return the bounded plan or synthesis, evidence and material uncertainty.
Reuse the entry and Story contract. Consult only the relevant section of
`engineering-delivery.md` for an unresolved engineering check, `adaptive-execution.md`
for an unresolved ownership/resource boundary, or
[Autonomous interaction](autonomous-interaction.md) for ambiguous authority or
dependencies. No routine companion-document read or agent per role.
Resume from verified original sources; assess plausible unrecorded impacts
before supported rework. Never imply an unsupported scope-change transition.

## Native graph planning

For new graph-led deliveries, use [Native orchestration](native-orchestration.md).
Choose a small default graph from the actual outcome and ownership boundaries,
or validate and preserve the supplied graph. Generate the execution plan from
the graph rather than maintaining a separate task graph by hand. Retain original
Intent identities, waiting goals, usable baselines and cumulative resource
limits across deliveries. Activation records the actual coordinator/dispatcher
sessions; it does not prove expertise or grant owner acceptance.
