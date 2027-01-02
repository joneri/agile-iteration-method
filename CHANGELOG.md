# Changelog

## 2027-01-02 - AIM release v5.7.1

- Recover a rejected Universal BYOB write after someone edits the card,
  even if they also moved it to the intended state. Uncertain writes stay pending.
- The Board holds affected Stories until the agent reconciles changed
  requirements. Keeping a frozen scope requires an explicit owner decision.
- Each retry gets a distinct operation ID. Existing 5.7.0 pending writes
  and receipts remain readable. Upgrade all agents sharing a checkout
  before writing new records. See [recovery steps](docs/workflow/user-stories.md#recover-a-rejected-write).

## 2027-01-01 - AIM release v5.7.0

- **Universal Bring Your Own Backlog (BYOB).** Ask AIM to work from a
  connected backlog. The agent maps fields and stages using the actions
  available in your account. Tested with Trello, GitHub Issues, ChatGPT
  Plans and Asana through the same contract.
- Follow the original item from Story details. AIM reads back each change,
  keeps unresolved writes visible to the agent and checks for duplicates
  before retrying. External closure alone cannot approve a Story.
- **Upgrade every agent sharing the checkout before connecting a new source.**
  AIM 5.6.0 cannot read the new connection records. Existing links and direct
  transports keep working. Local-only projects need no configuration.
- See the [BYOB guide](docs/workflow/user-stories.md#bring-your-own-backlog-byob)
  for required fields, permissions and recovery after an interrupted write.

## 2027-01-01 - AIM release v5.6.0

- **Bring Your Own Backlog (BYOB).** Work from Trello cards or GitHub
  Issues. Ask your agent to pick up an item or publish a local Story.
  Open the linked item from Story details on the AIM Board.
- Map AIM stages to Trello lists or report progress in comments. GitHub
  issues stay open through review and can close when AIM finishes the Story.
  The agent checks for changed requirements and repeat updates during work.
- Local projects need no configuration. Upgrade every agent sharing a
  checkout to 5.6.0 or later before linking the first Story. Older helpers
  cannot read a ledger containing external links.
- See the [BYOB guide](docs/workflow/user-stories.md#bring-your-own-backlog-byob)
  for connected apps, direct access and optional project settings.

## 2026-12-27 - AIM release v5.5.3

- Find ongoing work in **Active**, planned Stories in **Backlog** and older
  Epics in **All Epics**. Search by name or ID. The filter bar takes at most
  two rows, and the Board still opens with Stories from all Epics.
- Keep a selected Epic in view when its last active Story reaches Done.
  Board updates preserve the search, keyboard focus and scroll position.
- Epic counts include older Done cards without loading their details.
  Use **Show more** for those cards and **History** for earlier attempts.

## 2026-12-27 - AIM release v5.5.2

- Open large boards faster. Backlog, In Progress and Review load with up to
  five recent Done cards. The Done count includes every completed card in
  view. Choose **Show more** for older cards or open Graph for dependencies.
- AIM checks historical Git evidence in batches and sends a smaller response
  to the browser. The full `/api/board` response remains available.
- Hidden tabs pause polling. Returning to a tab refreshes the Board.
  A slow first load now gets a specific timeout message and a retry.

## 2026-12-26 - AIM release v5.5.1

- Pause, resume or send several cards to Review while a teammate edits
  another card. AIM keeps unrelated edits. If a selected card changes or
  has an active writer, the move stops before writing any of the selection.
- Copy one move from the Board or ask for specific cards in chat. Routine
  moves skip model budgets, agent scheduling and historical quality checks.
  Done still requires verification and the applicable decision.
- Keep existing project data and older commands. See the
  [card move measurements](docs/plans/story-administration.md#measurements-in-551)
  for the tested scope and limitations.

## 2026-12-26 - AIM release v5.5.0

- Move Stories between Backlog, In Progress and Review without rebuilding
  the delivery plan. The Board shows confirmed work and explicit starts in
  In Progress. Select several cards to prepare one request in AIM chat.
- Accept verified Stories together or separately, including results from
  different deliveries. Keep unfinished work open and reuse earlier checks
  for the result you reviewed. Ship Auto can finish explicitly delegated
  technical work. Product decisions you reserved stay with you.
- Start in GitHub Copilot, continue in Codex and finish in Claude Code in
  the same checkout. The project's local `.aim` data carries handoff notes,
  decisions and remaining work. Active writers keep their reservations.

## 2026-12-25 - AIM release v5.4.3

- Accept a deferred delivery after an independent recheck of its original
  requirements in a later Git revision. The Board shows the revision you
  accepted. Your local edits and the original review stay intact.
- Use one fresh test run for several criteria. Earlier plans, decisions and
  copies of old evidence cannot stand in for new results.
- Keep a request to defer separate from acceptance. AIM checks the recorded
  message and Git history and directs an unchanged original to the existing
  revision approval flow.

## 2026-12-25 - AIM release v5.4.2

- Run integration and behavior checks with a minimal environment, time and
  output limits. Request a trusted host sandbox for untrusted code.
- Keep imported text and earlier assessments separate from authority to
  proceed. Board handoffs preserve decision history and omit private notes.
- Preview cleanup of older AIM data and restore archived files without
  overwriting changes. Permanent deletion requires its own confirmation.
- Verify a pinned portable skill before and after installation. Releases now
  include checksums and require a security review tied to the candidate.

## 2026-12-25 - AIM release v5.4.1

- Filter the Board by current activity. A Story can be in progress while it
  waits for work, review or a correction. Working requires a recent report
  from the worker or host. A lost connection clears the live display.
- See confirmed activities, affected Stories and deliveries separately.
  The agent count stays unknown when the host cannot identify every worker.
- Inspect outstanding reservations with the read-only `activity-status`
  command. After five minutes without confirmation, check the host before
  retrying. Expiry alone never releases a writer’s reservation.
- Keep unresolved attempts visible in older plans, even after a later retry.
  Existing projects keep their history and decisions without a migration.

## 2026-12-23 - AIM release v5.4.0

- Choose a model and reasoning level for the whole job, or let AIM pick
  from approved, available options for coordination, development and review.
  Comparable results inform later choices. A recommendation cannot switch a
  running session or authorize a new one.
- Share a credit budget across roles. Account for work still in progress,
  protect the review reserve and reuse headroom as estimates change.
  Missing costs stay unknown. Provider billing limits remain separate.
- Give writers smaller tasks with observable checks. Keep tightly coupled
  behavior together until it works. Writers verify their own changes before
  independent review. Track findings against the exact revision tested.
- Follow progress with compact updates, reconcile interrupted work and
  try the interactive budget exercise in lesson 4 of AIM School.

## 2026-12-22 - AIM release v5.3.0

- Give AIM one goal. It can identify independent Stories and start them
  together when that helps and the host and budget permit it. As work
  finishes, the agent checks which dependencies have cleared and starts
  the next useful part. Small requests can stay with one author.
- Keep compatible edits in one checkout. When builds need isolation, AIM
  can use Git worktrees and integrate authorized changes into the intended
  local branch after checking the combined result. Conflicts pause the
  affected work. Interrupted integrations can resume without discarding edits.
- Review a combined delivery once or keep separate decisions for independent
  deliveries. Try the party planner exercise at the end of AIM School.

## 2026-12-15 - AIM release v5.2.0

- Work on independent Stories in parallel sessions in the same project.
  Pause, review and finish each delivery in its own time. AIM coordinates
  overlapping edits and keeps each delivery’s evidence and decisions separate.
- At handoff, see where to try the result and decide whether to accept it,
  request changes or review later. Acceptance records which version met the
  agreed criteria. Publishing and installing require separate authorization.
- Use `/aim approvals` or **For your review** in AIM UI to choose one result.
  Requested plans appear separately. Deferred work needs a fresh check.
  Changed evidence invalidates an old review request.
- Keep existing project history and in-flight work. A failed check on a
  correction prevents acceptance of the affected result while independent
  work can continue.

## 2026-12-21 - AIM release v5.1.0

- Ask “What did we miss here?” or use `/aim reflect` to review recent
  findings, rework and lessons from the current project. See the reported
  problem alongside the earlier review where available.
- During ordinary work, AIM can point to a related finding from a symptom
  or an affected file. A file match alone is a hint. Check the actual
  outcome and keep a regression that catches the original fault.
- Keep review text and feedback local. Shared lessons now indicate whether
  their current revision came from this checkout. Existing records work
  without migration. The optional review never changes project state.

## 2026-12-14 - AIM release v5.0.1

- Check what the recipient can actually use. Direct and Native now ask for a
  fresh observation when first use or a handoff depends on unstated context.
- In Native, bind the trial to an existing delivery journey. A missing
  prerequisite, shared author session or incomplete trial prevents a positive
  final assessment. Unrelated core checkpoints can still proceed.
- Keep the original AIM 5 first request as a regression case. Check the
  corrected request from an empty folder through the resulting application.
  Bind the public guidance review to the actual card and clipboard.

## 2026-12-14 - AIM release v5.0.0

Describe what someone should be able to do. AIM chooses how to deliver it.

- Direct gives one author a bounded change, four engineering perspectives
  and runnable checks in the real product. Keep existing approvals and commitments.
- Native coordinates shared work, review and recorded decisions. Continue a
  review interrupted by source changes by reconciling its attempt and refreshing
  affected evidence. Preserve previous findings, authority and resource limits.
- Both routes can use Localities, project skills, nearby tests and a relevant
  lesson. Recheck advice against the current project. Older lessons are flagged
  after 90 days. Keep role labels out of routine conversation.
- Test an important effect early. Check the first write through a separate
  reader, then try the next action before a reload can hide a regression.
  Investigate which change introduced a failure with a repeatable check.
- The portable skill, adapters, website, film and six AIM School lessons now
  cover both routes. Existing managed deliveries keep their recorded policies
  and protocol versions. No migration of project history is required.

## 2026-12-12 - AIM release v4.9.0

Continue authorized product work with original intent and early independent review.

- Bind new plans to immutable original-request text and adopted context, separately
  from interpreted outcomes; carry them into assignments, review and owner context.
- Select one current action with `continuation-context` and apply it through
  idempotent CAS `continue`, preserving all existing readiness and authority checks.
- Preserve a pending owner decision while explicitly deferring execution focus
  for separately authorized work; retain old scope, receipts and all resources.
- Require usable-core publication, separately declared independent assessment and
  checked expansion within the same writer attempt for new material plans.
- Extend exact append-only proof recovery to actual early Reviewer reads, retaining
  original receipts, prerequisites, known negative findings and current proof fences.
- Show committed administration, assessed product checkpoints and reported/unknown
  resources in ordinary receipts, status and the local Board.
- Exercise the supported path with actual separate host agents, meaningful negative
  review, correction and controlled interruption/resume; label synthetic decisions.

Historical frozen plans retain their contract. Explicit legacy planning is labelled
unassessed for the new controls. These checks do not authenticate identities, prove
semantic completeness, measure unavailable usage or intercept arbitrary host calls.
The complete skill, runtime, schemas, references and release assets must update together.

## 2026-12-11 - AIM release v4.8.23

Describe AIM as a method and toolkit for delegated AI-assisted product development.

- Lead the homepage, README and product guides with explicit mandate, original
  intent, continuing review and continuity of the product commitment.
- Separate the complete-product ambition from supported executable checks and
  the product/engineering judgments people and agents must still make.
- Describe actual scope, fingerprint, receipt, declared-authority and recorded
  allowance checks without implying authenticated human decisions, semantic
  completeness, universal tool interception or guaranteed agent compliance.
- Keep Strict/manual approval supported and Strict as the unspecified default;
  distinguish decision handling from Ship/Loop delivery style and actual delegation.
- Align School, current press copy and bundled core introduction; preserve
  historical evaluation results and their limits. Update maintainer document
  presence checks to the revised information headings.

This is a documentation and positioning update. It adds no runtime policy,
mandate, resource allowance, approval gate or new empirical effectiveness claim.
Update the complete skill and bundled references together.

## 2026-12-11 - AIM release v4.8.22

Clarify verification of consequential state-history loss (PR #27).

- Inspect stateful search, scheduling and recovery logic for merging, pruning,
  retention or fallback that discards history needed for later decisions.
- For a consequential unresolved risk, compare a small valid counterexample
  with an independently justified outcome or bounded exhaustive oracle. Include
  histories that look alike to the implementation but require different decisions.
- Keep checked inputs, outcomes and remaining limits in existing evidence.
  One passing example or local repair does not establish correctness for all states.
- Regenerate the complete installable skill and refresh current release guidance.

This is a risk-based method clarification, not a new mandatory campaign, report
or approval gate. Runtime behavior, historical scopes, owner decisions and
resource allowances are unchanged. Existing release and packaging checks verify
coherence and regressions, not improved agent adherence or general effectiveness.
Update the complete skill and bundled helpers together.

## 2026-12-11 - AIM release v4.8.21

Recover premature final-review bindings without restarting unchanged product work.

- Require a finalized content-addressed `review-handoff` before every supported
  final-review activity completion, including previously frozen execution plans.
  Bind the actual activity start, sources, original requirements and declared
  reviewer/implementer sessions. Raw or unfinished drafts cannot complete it.
- Add `repair-review` for one exact completed current review receipt. Retain the
  original receipt and expected/observed proof anomaly in an append-only journal;
  replace only effective proof after checking unchanged product and prerequisites.
- Preserve campaign/model history, consumed starts and allowances, frozen scope,
  existing quality evidence and unrelated owner blocks. No new campaign, quota,
  administrative exception or fabricated acceptance is created. Current genuine
  owner decisions can then be recorded through normal readiness and acceptance.
- Keep negative finalized reviews recordable and readiness-blocking. Concurrent
  changes reject atomically; identical current-CAS retries add no revision.
  Accepted/cancelled deliveries cannot receive a new repair. Successive proof
  corrections retain a checked chain without reviving retired corrupt drafts.
- Explain the supported recovery in normal stale-proof feedback and teach the
  reviewer/coordinator final-reference exchange in the complete portable package.

Compatibility: no migration or change to approved historical scopes. Update the
complete skill and helpers together. All new supported review completions gain
the handoff guard; old completed receipts remain readable and explicitly repairable.
Regression controls and independent review cover exercised boundary cases, not
reviewer honesty, arbitrary external writers or unsupported direct ledger edits.
No measured productivity or general cost improvement is claimed.

## 2026-12-07 - AIM release v4.8.20

Preserve original product requirements and keep review administration moving.

- Include original Intent/Epic context, shared requirements and plan evidence in
  Native assignments before development and independent review.
- Activate a brief whole-product assessment in new delivery plans. A declared
  product gap or missing decisive evidence blocks readiness even when narrow
  checks pass; the assessment remains reviewer judgment, not machine proof.
- Save immutable review versions with `review-record --save`. Continuing review
  retains previous evidence; identical retries reuse the saved version.
- Prepare validation and acceptance in one atomic operation when proof is
  complete, retaining independent review, quality, coverage and correction-link
  checks. Failed preparation leaves the ledger unchanged.
- Recognize actual contextual owner decisions promptly and distinguish remaining
  verification from recording the decision. No approval formula, extra owner
  gate, universal GUI check or automatic acceptance is introduced.

Compatibility: historical scopes and acceptance remain unchanged, with no
migration or resource renewal. New scopes activate the outcome-assessment policy;
upgrade the complete skill and bundled helpers together. Existing work retains
its frozen policy and benefits from updated assignment context and instructions.

Evidence: all 1,038 committed tests passed on the reviewed correction, including
real CLI/ledger counterexamples and valid controls, with independent review and
clean source validation. Required exact-source release and publication checks
still apply. These results establish detection for exercised cases, not a
measured productivity improvement or guaranteed future agent adherence. See
`docs/features/aim-product-continuity.md`.

## 2026-12-06 - AIM release v4.8.19

Make consequential verification evidence explicit in ordinary engineering work.

- Observe final state and relevant consumer effects, including received arguments
  under the boundary's specified normalization contract. A success message or
  copied producer request alone cannot establish the outcome.
- Keep fault challenges optional and isolated. Require a passing valid control
  and the relevant behavioral assertion failure before calling a fault detected;
  setup failures and unrelated crashes do not establish that detection.
- Use meaningful mutation survivors to investigate missing input combinations,
  assertions and exercised dependencies. Add no fixed mutation score, test quota
  or mandatory per-item mutation campaign.
- Distinguish failure-seeking test selection from representative quality
  evaluation. Preserve required checks and every agreed acceptance criterion.
- Add concise Dev/Reviewer applicability cues, regenerate the complete portable
  package and update the homepage and AIM School teaching. Preserve the existing
  independent expectation review before coding and historical evaluation results.

Compatibility: no runtime/schema change or active-project migration. Existing
scope, resource limits and human acceptance authority remain unchanged. Upgrade
the complete skill through the normal installation/update route.

Evidence: independent review and a frozen ten-case paired instruction-use
exercise. Both variants matched eight oracle verdicts, produced six inconclusive
verdicts and tied. Two oracle mismatches reflect underspecified evidence semantics
or schema. The exercise demonstrates no improvement in false-pass detection and
supports no general quality, adherence, time or cost claim. See
`docs/features/verification-evidence-results.md` and its retained raw comparison.
Required exact-source release and publication checks still apply.

## 2026-11-30 - AIM release v4.8.18

Let projects keep growing without arbitrary lifetime limits.

- Remove the 256-Story limit and related count ceilings for requirements,
  deliveries, history, evidence and review records. Keep original identities,
  requirements, decisions and actual acceptance intact.
- Remove accumulated-store quotas that can block valid continuation. Retain
  terminal Codex dispatch receipts instead of discarding them after 128 entries.
- Remove arbitrary count and revision ceilings from the shared learning registry
  and the older portfolio catalog and snapshot paths.
- Accept valid resource amounts beyond former representation ceilings while
  preserving the exact owner-approved allowance, monetary caps, cumulative
  spending and host capacity. Upgrading grants no additional resources.
- Use topological traversal for deep dependency chains, retaining cycle and
  unknown-dependency checks. Synchronize normal readers, writers, schemas,
  independent review and the complete portable skill package.
- Preserve safe paths, atomic writes, stale-source/revision rejection and limits
  for individual requests, evidence, transport messages and compact outputs.

Compatibility: no project migration or history deletion is needed. Upgrade
consuming helpers consistently before growing data beyond older versions' limits.
There is no claim of unlimited hardware capacity or a new Enigma benchmark.
This patch does not change startup resource-frame approval behavior.

## 2026-11-29 - AIM release v4.8.17

Correct implementation work before Review and give genuinely new requests their
own finite resource frame.

- Allow same-scope Native rework after completed or failed implementation work
  in the current generation, including a delivery blocked from in-progress.
- Retain pending human checks, failed results and earlier core verification in
  history; require fresh core proof before Review. Any recorded running worker,
  including an older retained receipt, prevents restart.
- Reject premature or repeated resets without new terminal work. Preserve
  existing later-phase rework, scope, authority and cumulative resources.
- Distinguish original-scope corrections from genuinely new owner requests.
  Use the existing separately approved plan for a new outcome and its own finite
  frame; preserve prior spending and outer limits. One active delivery remains
  the rule, with actual human authority required for replacement.
- Clarify units: model-pool starts count selected children; Native checkpoint
  budgets count product-work attempts, including reads and diagnostics.
- Include the helper and guidance in the complete portable skill; update AIM
  School and release material. GitHub #24 informed outcome-based expectations.
- Keep the skill entry within its existing 24,000-byte limit by shortening
  routing prose; detailed safeguards remain in the already required references.
  The unpublished v4.8.15 candidate was stopped by that release check. Its tag
  and failed CI evidence are preserved; it was not installed globally.
- Recheck the existing bundled-role claim against the reviewed TDO guidance
  and refresh only its changed source fingerprint. The unpublished v4.8.16
  candidate passed tests and installation checks but stopped at this stale
  evidence record; retain its tag and failed CI without publishing it.

Compatibility: no migration, automatic budget renewal, invented acceptance or
interruption of active work. Corrections do not become new requests merely to
reset resources. The separate-plan route reuses supported approval/activation;
this patch does not add concurrent deliveries or a new budget command.

Verification: the previously failing installed path, five rework controls,
29 model-pool controls, 32 Story controls, 34 delivery-quality controls, packaged
CLI use and independent review support the source correction. Two targeted
regression tests were added; existing evidence is reused. Required release gates
still apply. No new Enigma run or general productivity gain is claimed.

## 2026-11-19 - AIM release v4.8.14

Extend an exhausted model-pool start allowance within the same delivery.

- Route a bounded extension to the actual resource owner using
  `model-budget-context` and `model-budget`. Delegated owners need the existing
  scoped `orchestrate` permission and remaining `maxAdditionalAttempts`.
- Append the decision and allowance without rewriting the original pool, scope,
  approvals, model choices, observations or historical receipts.
- Link a shared Native campaign grant explicitly and count it once. Preserve
  earlier spending; all activity starts after an extension consume its slots.
- Reject wrong owners, stale or replayed answers, overlapping extensions and
  exceeded cumulative mandates. Existing monetary caps and unknown costs remain
  binding; extra starts do not grant extra money or product acceptance.
- Include the helper, schema and documentation in the complete portable package.
- Include the new module in every adaptive installation footprint as well.
  The unpublished v4.8.13 candidate was stopped by existing installed-package
  checks; its tag and failed release evidence remain preserved.

Compatibility: existing deliveries require no migration. An extension needs an
actual new scoped owner decision; upgrading alone renews no resources. Legacy
campaign grants without an original start anchor are reused only when unchanged
context proves that none of their starts was spent; otherwise a separately
approved allowance is required. Arbitrary host calls and provider billing remain
outside helper enforcement.

Verification: 28 model-pool controls, six existing delegation controls, a separate
review with an independent counterexample, and actual packaged CLI preview/apply.
Reuse these source-correction results with the required release checks; no new
Enigma run or general productivity claim accompanies this patch.

## 2026-11-14 - AIM release v4.8.12

Preserve substantive outcome review while keeping restraint in new tests.

- Choose observations that distinguish the agreed outcome from consequential
  failures; reuse sufficient evidence and allow zero new automated tests.
- Classify findings by consequence to binding outcomes and agreed quality.
  Green tests, repair effort or an advisory label cannot waive material defects
  or missing decisive evidence before readiness.
- Route material gaps to authorized correction and affected re-review. Preserve
  the existing owner path for actual scope, quality or resource conflicts;
  required engineering verification cannot be deferred to user acceptance.
- Align Reviewer/TDO instructions, Native review assignments, the Copilot
  readiness instruction, the portable skill and public guidance.

Compatibility: runtime and schema contracts are unchanged. No new gate,
report, test quota or active-project migration is introduced. Existing plans
and acceptance authority remain intact.

Verification reuses the existing suite and an independent review with bounded
decision scenarios. The method still depends on semantic review judgment;
these observations do not establish future defect-rate or productivity gains.

## 2026-11-13 - AIM release v4.8.11

Make restraint the default when authoring new automated tests.

- Reuse or extend meaningful existing tests. Add new tests for consequential
  regression risks not already covered; zero additions is a valid outcome when
  existing checks and actual use sufficiently establish the result.
- Prefer observable behavior and independently justified expectations. Avoid
  duplicate cases, implementation mirrors and mocks that remove the behavior
  under test. Test quantity and coverage growth are not delivery goals.
- Apply this judgment within normal implementation and continuing review, with
  no new gate, report, mutation campaign or mandatory human cleanup step.
- Preserve product obligations, meaningful risk coverage, existing required
  project/release checks, historical plans and actual owner acceptance.
- Align portable instructions, engineering/role guidance and public teaching.

Verification uses the existing checks and independent review. No new automated
tests, runtime/schema change or measured productivity claim accompanies this
instruction refinement.

## 2026-11-13 - AIM release v4.8.10

Use the working product early and keep verification proportionate.

- Let actual use and the intended experience drive review. Make a usable result
  or preview available while Ship continues, without a new gate or feedback stop.
- Continue the same independent review from the first usable core through final
  integrated readiness. Reuse current observations; a phase change alone does
  not require another test campaign.
- Remove mandatory creation of verification recipes and user-route maps. Use
  existing checks and direct observations; add automation for consequential risks
  or worthwhile repetition and stop expansion when it cannot improve the product
  or change readiness.
- Describe new qualitative checks by outcomes and proportionate observation
  alternatives. Preserve historical frozen plans, numeric comparability, binding
  product obligations and actual owner acceptance. No schema migration.
- Include the recent domain-reference refinement: supported implied product core
  remains relevant in short requests; explicit simplifications take precedence.
- Align role instructions, Native graph prompts, homepage, School and portable
  skill. All guidance is general across models and product domains.

Verification: independent instruction-use review and affected existing checks;
required repository, package, installation and publication validation. These
changes carry no measured speed, cost or product-quality improvement claim.

## 2026-11-13 - AIM release v4.8.9

Choose an approved model and reasoning pair for each child assignment.

- Freeze exact allowed pairs and cumulative child-start/cost-reservation limits
  in the Native delivery plan. The coordinator chooses within approval by task,
  risk and remaining resources, with an explicit rationale and native launch
  parameters. Keep requested settings separate from reported or unknown usage.
- Preserve failed/retried/reworked/reviewer attempts and maximum known charges.
  Account finite decimal reservations exactly; a running observation can expose
  an overrun before another start. These limits are not provider billing caps.
- Reject pooled work in the current bound-thread UI bridge, which cannot launch
  children with separate settings. Pool-absent historical plans keep their contract.
- Include accepted issue #25: the receiving agent coordinates by default; explicit
  handoff binds the real sessions, makes the former layer a relay and retains history.
- Include accepted independent expectation review before material plan freeze and
  early independent scrutiny of the first functioning core. Retain final integrated
  review and actual owner acceptance. Refresh School, public guidance and package.

Verification: Native ledger/CLI/launch-consumer regressions, three authorized
short native child responses with distinct requested pairs, independent core and
final review, full repository and release checks. Host model/effort/cost telemetry
was unavailable in the live probes; no new quality, speed or cost benchmark.


## 2026-11-08 - AIM release v4.8.8

Preserve Native Story history within independent storage and input limits.

- Write the complete compact JSON document when indentation would exceed the
  Native history limit. Keep string content, retained decisions, atomic writes
  and stale revision checks. Reject compact documents that still exceed the cap.
- Use a 10 MB Native history limit for writes, reads and observation consumers.
  Keep request and evidence limits separate.

Verification: five existing boundary and history regressions on the combined
portable package, plus independent review and an exact UTF-8 boundary check.

## 2026-11-01 - AIM release v4.8.7

Correct four reported P2 defects in retries, retired corrections and UI freshness.

- Verify current effective baseline locations when replaying an earlier recorded
  relocation after chained moves. Deleted obsolete copies no longer break an
  identical current-CAS retry; original receipts/history stay unchanged and
  changed effective bytes or actual proof still reject without writes.
- Retain cancelled/replaced deliveries as provenance targets while excluding
  their outgoing corrections from current owner-decision proof and readiness.
  A Story reused in a new active correction still requires fresh current proof.
- Default an omitted planning-candidate priority only on insertion. Retrying a
  sourced candidate alone or in another batch order preserves priority, creation
  time and unchanged backlog bytes; explicit reprioritization remains supported.
- Include the backlog runtime helper in both UI payload fingerprints, so a
  helper-only update detects and replaces an old backend without a version bump.

Verification: all four new regressions fail on the previous implementation;
focused positive/negative helper and real UI-process tests, independent review,
full repository tests, public skill installation and release validation. No
consuming-project ledger is automatically rewritten.

## 2026-11-01 - AIM release v4.8.6

Preserve verified historical read inputs without restarting completed work.

- Add `relocate-bindings` for the latest completed read activity in the current
  implementation generation. Verify identical saved source bytes, original
  receipt identity, fresh actual proof, current CAS and activated Native coordinator.
- Append exact source-to-baseline mappings with reason, evidence and time. Keep
  original receipts, dependency digests, scope, phase, work attempts and all
  campaign/resource history. An already-running downstream attempt can complete
  as the same attempt, including at an exhausted work budget.
- Resolve baseline locations consistently in Graph and Native dependency/priority
  checks. Rework retains old mappings without applying them to another receipt
  or generation. Identical current-CAS retry performs no extra write; unsafe or
  changed destinations reject atomically and later corruption becomes stale.
- Keep write outputs, final review, product bindings, quality measurements and
  progress observations on their actual current proof. Historical relocation
  neither grants new work nor renews resources. Bind early read inputs to saved
  baselines before planned writes, as documented in the installed role guidance.

Verification: positive/negative helper and real CLI regressions, same-running-
attempt completion with unchanged exhausted resources, later-generation and
current-product counterexamples, independent review and the complete release gate.
Existing project state is not automatically rewritten; new optional relocation
records require the new helper. No general performance or cost claim.

## 2026-11-01 - AIM release v4.8.5

Let the human owner retire obsolete approved work without losing its history.

- Add read-only disposition context, present-authorized cancellation and atomic
  replacement of an approved, unaccepted delivery, including blocked work.
  Keep the full frozen delivery, prior phase/reason, decisions, proof and attempts.
- Release current Story cards to draft and the single active delivery slot;
  create replacements as separate unapproved plans. Never imply acceptance,
  new execution authority, resource renewal or Epic closure.
- Bind exact operation, reason, prior delivery and replacement scope to a typed
  human decision and CAS. Reject old gate decisions, changed scope, running
  workers and invalid replacement plans without partial writes.
- Retire only the obsolete Native owner priority with recorded before/after
  context. Preserve all campaign and resource history. Show cancelled work as
  history in the board/graph and explain approved cancellation/replacement in UI.

Verification: focused lifecycle, authority, CLI, board/graph and actual next
Native dispatch regressions; complete repository/package validation and separate
review. Distributed through the standard public Agent Skill and the v4.8.5
GitHub release; existing project ledgers remain unchanged until an actual owner
uses the supported disposition.

## 2026-11-01 - AIM release v4.8.4

Record actual owner approval of existing Native work without inventing past gates.

- Add explicit present-authorized reconciliation for already implemented,
  independently reviewed and human-approved Stories without an original delivery.
  Keep the original IDs, requirements, missing activation and evidence chronology;
  commit the typed journal and original cards together.
- Require exact current scope, actual human authority, separate review, complete
  criterion coverage and fresh source/package evidence. Reject stale or unrelated
  requests atomically; an identical current-CAS retry returns the original receipt
  without a second write. Existing deliveries and resources retain their history.
- Provide read-only dispatch-check using the actual activity-start checks. Record
  the real approved start before host dispatch; a plan or ready card alone is not
  activation. Hosts remain responsible for arbitrary direct tool calls.
- Keep Epic closure a separate owner decision, supported by the typed disposition.
  Package the helper in both public skill and adaptive distributions. Preserve
  the current AIM School and website guidance with a release-specific review.

Verification: maintained positive and rejection regressions, full repository and
package checks, genuine independent review, and an actual three-Story acceptance
reconciliation with unchanged history and an idempotent replay. Product approval
and current reconciliation authority remain separate; manually launched binary
identity was not independently observed. No general model, cost or quality claim.

## 2026-11-01 - AIM release v4.8.3

Continue the same Native delivery after a requested correction without a deadlock.

- Start a fresh activity before editing code after supported rework. Preserve
  earlier receipts as history and require current implementation and review proof.
- Provide explicit recovery for older stuck deliveries with recorded rework;
  refuse recovery while any actual activity is running. Existing histories keep
  their original interpretation until supported rework is explicitly requested.
- Preserve the approved scope, owner mandate, cumulative resource campaigns and
  acceptance gates. A new correction round cannot renew an exhausted work budget.
- Retain all 4.8.2 delegated escalation and Native completion corrections.
  Regenerate the public skill and align current release and press metadata.

Verification: reproduce the original failure in installed AIM 4.8.2, four focused
regressions, sixteen affected compatibility/schema checks, independent review
and actual rework in this delivery. Existing product projects remain untouched;
no Enigma campaign or baseline matrix was run.

## 2026-11-01 - AIM release v4.8.2

Route internal escalations to the explicitly delegated owner and consume its bounded answer.

- Expose the pending recipient, response destination and current decision context.
  Coordinators send or retrieve the internal request through the host and retain
  the attributed answer, keeping the human out of routine process relays.
- Add explicit bounded resource delegation alongside the existing owner identity
  and mandate. Count additional attempts across outcomes and deliveries; progress,
  resumed sessions and new activities cannot replenish a finite resource grant.
- Reject wrong-owner, stale, replayed and outside-mandate answers. Keep resource
  decisions separate from delivery acceptance and actual human authority.
- Pass the full Native ledger into completion checks at review and validation,
  allowing a fully evidenced Native delivery to finish its normal gate chain.
- Retain all 4.8.1 outcome-scoped/concurrent observation and history corrections.
  Existing frozen plans and consuming-project state remain unchanged by upgrade.

Verification: focused isolated ledger regressions, an actual bounded inter-agent
request/answer exchange, independent review and current package/release checks.
Host messaging must actually deliver or retrieve the request; projected routing
alone is not a delivery receipt.

## 2026-11-01 - AIM release v4.8.1

Correct Native outcome observations and retain bounded observation history.

- Match positive proof to the complete outcome-owned portion of a completed
  activity receipt, allowing cohesive activities to cover several outcomes.
- Accept concurrent results in either completion order while retaining actual
  worker/activity/attempt identities and the append-only arrival journal.
  Evaluate progress by launch attempt so a delayed result cannot erase newer
  failure, reset newer work or renew consumed diagnostic information.
- Select logically newest proof and checkpoints. Preserve superseded-attempt,
  source, receipt-evidence, prerequisite and scope fences, with bounded shared
  dependency checks.
- Support up to 128 imported observation snapshots, retaining full validation,
  the existing 2,000,000-byte limit and atomic rejection at either limit.
- Regenerate the portable skill and align release metadata and public assets.

Compatibility: existing ledgers and approved scopes are preserved. No schema
migration or new owner authority is introduced. The history limit is finite;
Native source-checkpoint and host-enforcement limits remain unchanged.


## 2026-10-31 - AIM release v4.8.0

Connect original outcomes to executable work graphs and durable continuation.

- Construct cohesive delivery, maintenance repair, independent branch or bounded
  investigation graphs, or validate a supplied graph without rewriting its origin.
  Generate the executable activity plan from outcome-to-Story bindings.
- Activate actual coordinator and upstream dispatcher sessions against the frozen
  scope. Retain original outcome campaigns in the same product ledger across
  deliveries, activities, techniques and restarts.
- Preserve usable baselines, integrated progress, failures, waiting original goals
  and observed/unknown resources. Component passes and heartbeats do not reset
  stagnation; a baseline rename cannot launder regression into improvement.
- Check consequential continuation choices at supported Native activity and
  Codex bridge dispatch boundaries, preserving ordinary dependency and freshness
  fences. Allow bounded new diagnostic information without unlimited retries.
- Package the helpers and progressive contract for Codex, Claude Code and Copilot;
  explain default/custom graphs, independent review and actual host limits.

Compatibility: Native orchestration is an explicit optional frozen plan contract.
Existing plans, accepted evidence, legacy workspaces and approval authority are
not migrated. Upgrade does not modify consumer projects automatically. CLI
session/capability declarations are not authentication. Portable instructions
cannot intercept out-of-band host calls. The level-building comparison informed
the owner's selection; no general Superpowers superiority or subscription/token
savings are claimed.


## 2026-10-29 - AIM release v4.7.7

Keep `/aim graph` explanations bound to the selected recorded evidence.

- Name the selected delivery and source. Draw factual arrows only from returned
  edges; empty edges do not prove independence, absence of blockers or authority.
- Keep proposed sequencing and next steps separate as recommendations. Expose
  observations, stale sources and conflicting labels without silently relabelling
  nodes or presenting observed work as native acceptance.
- Clarify that native plans may be unapproved and that lifecycle fallback applies
  specifically to native deliveries without an execution plan.
- Add an actual-command regression for a selected observation with no edges and
  copied unrelated labels; retain exact scope, source limitations and ledger bytes.
- Regenerate the public skill and align ordinary release metadata and press copy.

Verification covers bounded data preservation, package routing and reporting
contracts; universal future model adherence is unproved. Runtime projection, UI,
roles, gates, authority boundaries and schemas remain unchanged. No migration.

## 2026-10-29 - AIM release v4.7.6

Show the current AIM UI accurately on the website and in Graph guidance.

- Replace the selected Board and Graph screenshots with unedited, verified
  captures of the five-column Story board and Story dependency view. Use new
  asset URLs, accurate dimensions, accessible descriptions and explicit synthetic
  example captions with the actual capture version (4.7.5), date and checkpoints.
- Clarify that `/aim graph` projects approved activities or native lifecycle
  checkpoints, while AIM UI Graph presents Story dependencies and external inputs.
- Require both current screenshots in the existing publication gate; retain
  former images byte-identical as historical URLs and preserve study evidence.
- Regenerate the public skill from canonical guidance and refresh release metadata.

Command and UI behavior, gates, authority boundaries and runtime/package formats
remain unchanged. No project migration is required.

## 2026-10-29 - AIM release v4.7.5

Make website link previews match the current AIM 4 identity.

- Publish a 1200×630 preview card and 192×192 icon composed from the unchanged
  approved AIM 4 logo and current product copy. Preserve protected older artwork.
- Point Open Graph, Twitter cards, structured image metadata, browser/apple
  icons and the README image at current assets. A new preview URL separates
  the card from the older image cache; icon URL remains stable.
- Update the sitemap to the actual content-modification date.
- Validate preview metadata, packaged image dimensions and duplicate icon
  declarations in both source and assembled artifacts, including HTML rel casing.

Google and other consumers choose when to recrawl cached page/image metadata.
Google uses one favicon per hostname, not an independent icon per repository
subpath. This correction does not guarantee an immediate preview/search change.
Runtime, schemas and package format remain compatible; no project migration.

## 2026-10-29 - AIM release v4.7.4

Use the host platform’s tool capabilities proportionately, including MCP, while
preserving evidence, correctness and user control.

- Discover only needed tools through native search or the exposed equivalent;
  reuse session capability knowledge until a relevant change or failure.
- Prefer source-side filters and bounded results. Use supported native
  programmatic processing for large predictable responses; keep small calls
  direct and fall back to ordinary bounded calls when support is absent.
- Preserve sources, counterevidence, partial failures, omissions and inspectable
  raw evidence. Keep dependencies, approvals, write order and unknown-effect
  recovery intact; code grants no additional authority.
- Keep start instructions short and load detailed tool guidance only when needed.
- Regenerate the public skill and promote the capability on the website and
  in the press package with explicit host-dependent availability.

Validation: 826 native tests, independent review and a bounded real MCP witness.
The native selected result was 707 bytes versus 38,013 raw-result bytes from the
same retained response. This is result-payload evidence, not a whole-run token,
time or subscription saving. Fallback and effect cases are isolated examples;
provider-wide compliance is unproved. Tokens and usage cost remain unknown.

Compatibility: runtime, backlog/state/installer schemas and public package
format remain unchanged. Existing installations need an explicit skill update;
no automatic migration or active-project state rewrite is performed.

## 2026-10-27 - AIM release v4.7.3

Complete Story continuity across original and corrective deliveries. Unfinished
native and observed obligations stay on the main board across focus changes;
actual acceptance, requested changes and original delivery identity remain visible.

- Optional requirement-bound `corrects` links connect corrective Stories to
  original delivery/Story/criteria without creating execution dependencies.
- Revalidate and explicitly resubmit the original scope after a correction.
  Copy one original-delivery owner request containing all original Stories,
  linked proof, earlier decisions and approve/change/review-first choices.
- Bind incoming correction context to native acceptance and new observed owner
  decisions. Changed proof or requirements requires fresh context; accepting a
  correction never accepts the original or unrelated Stories.
- Preserve historical snapshots, accepted scopes and older no-link digests.
  Explicit native correction links tolerate native progress/unrelated ledger
  changes only while their complete frozen original scopes and source proof
  remain current. Ordinary observations retain their existing ledger binding.
- Keep approved-scope cancellation/replacement unsupported and visible as a
  tooling limitation. Display relations never retire an original obligation.
- Move detailed local runtime access documentation behind a short skill link.

Diagnostic work stays connected to the agreed user outcome and cumulative
resources, including work inside an ongoing assignment and outside Graph.

- After two failed attempts on an activity, native Graph requires a current
  bounded reassessment before another retry. Independent ready work can continue.
- Bind reassessment to attempt history, current prerequisite receipts and
  recorded failed work. Reject stale answers; preserve original quality targets.
- Trigger coordinator reassessment at actual Codex, Claude Code and Copilot
  entries and in the Dev role when diagnosis repeats or materially expands.

Method-learning follow-up now separates product disposition from method cause.
The read-only `aim_engineering.py learning triage --record <existing-record>`
consumer reports unknown causes, recorded current method defects and unassessed
advice separately. Missing causal evidence never becomes an automatic exclusion
or repair task. Retained corrections and valid pre-readiness detections stay
closed; referenced private origins are not followed.

Existing installations require an explicit upgrade. No automatic migration,
consuming-project mutation or historical ledger rewrite is performed.

## 2026-10-21 - AIM release v4.7.1

Record human and explicitly delegated owner decisions once in the exception
runtime. An atomic scoped decision journal drives Story status through ordinary
UI polling; no separate status edit/import follows acceptance or requested changes.
Preserve owner mandates, selected criteria, idempotent retries and historical
receipts. Progress refreshes cannot undo matching decisions or accept new scope.

Restore the live User Story board as the AIM UI entry point. Primary navigation
is Board and Graph. Preserve Backlog and Ready; consolidate technical checkpoints
under Review with an explicit Waiting for you label. Expand cards for criteria,
source evidence and retained decisions. Persisted card movements animate without
repeating on unchanged polling; reduced-motion and keyboard focus are preserved.

Graph now explains Stories and explicit prerequisite Story links, with external
inputs in the inspector. Add optional structured dependencies and external inputs
to the requirements contract, including readiness validation and frozen scope
binding without changing existing scope hashes.

Keep structurally valid Stories readable when evidence is stale; disable native
delivery actions and retain diagnostics in details. Import authorized exception
work as attributed, source-bound snapshots without rewriting native gates.
Explicit current/history scoping keeps earlier attempts accessible without
crowding the active board or inventing acceptance. Historical imports can retain
the current selection; previously retired native scopes stay historical when
another delivery becomes current. Superseded blocked scopes remain labeled,
with accepted corrections recorded separately against their actual evidence.

ParaClones verifies the consuming-project correction: accepted Mac, vertical,
game-feel and QoL-correction work appears as Done in History; blocked replaced
scope, rejected playtests and pending assessments retain their actual decisions.
The original native ledger and pinned method package remain unchanged.
AIWebSite is the reference: three Ready Stories and five Backlog Stories.
Accepted Done cards remain beside current work on the main board. History isolates
superseded, rejected and earlier unfinished attempts without changing their records.

## 2026-10-19 - AIM release v4.7.0

Start project preparation from the supplied intent in the same agent-led flow.
AIM reuses relevant current context, calibrates missing or stale repository
knowledge, then configures applicable project agents and available role skills
before continuing with Epics and Stories.

- Empty projects start with explicitly provisional facts and bundled role skills;
  capabilities are verified as the stack and code take shape.
- Current profiles and unaffected roles are reused. Existing write footprints,
  user overrides, protected files and frozen delivery authority remain binding.
  Intentionally absent external/portable project files do not trigger setup.
- Report actual skill availability and host reload requirements. Missing native
  configuration never waives independent material review.
- Keep `/aim calibrate-repo` and `/aim configure-agents` available for explicit
  refreshes afterward. Status, Discuss, Graph and ordinary continuation keep
  their existing semantics.
- Align native and portable entries, current onboarding guides, website setup,
  agent instructions and press material. Ship remains the default; Loop, Graph
  engineering and AIM UI retain their released behavior.

This is agent-orchestrated preparation, not a standalone automatic CLI command.
Validation covers startup boundaries, independent agent-performed fixtures,
package/official CLI checks, browser copy and responsive layout, the full test
suite and ordinary release/publication gates. Runtime and schema versions remain
unchanged. No new application score or general speed benefit is claimed.

## 2026-10-19 - AIM release v4.6.1

Align current guidance, generated packages and public communication with Ship,
Loop, Graph engineering and AIM UI. Ship remains the default; Loop preserves
Done Increments with recurring owner feedback.

- Attribute accepted deliveries in AIM UI to the actual recorded actor, including
  delegated agent decisions and human overrides. Pending decisions name the
  designated owner without granting authority.
- Route current Stories, exact action envelopes and legacy Epic workspaces to
  their own authoritative state across core, adapters and troubleshooting.
- Document native Epic closure, valid independent-review fallback and installation
  into a separate consuming project. Retain the original legacy protocols.
- Correct the feature map's default Increment view and legacy control boundaries;
  include Graph in the complete native command family.
- Align native adapter Graph routing and the validator's current command inventory;
  keep retired Reflect aliases in compatibility checks.
- Add regression checks for current release claims, feature/command coverage,
  source routing and the rejected self-install recipe.

Validation includes native policy and UI regressions, actual browser journeys,
independent review, the full test suite, isolated official skills CLI installs
and release/publication gates. Runtime/schema/package-format versions and frozen
historical evidence retain their original identities. No new application score
or general product-quality or efficiency claim is made; AIM UI remains Beta.

## 2026-10-18 - AIM release v4.6.0

Ship is the default for new work: complete the agreed product before final
acceptance. Choose Loop for useful Done Increments with recurring owner feedback.

- Keep delivery style separate from Strict/Auto approvals and resource depth.
- Recommend Graph engineering for explicit product ownership, dependencies,
  delivery and independent verification. Preserve AIM Graph and its activity gates.
- Let a named agent owner approve or accept only explicitly delegated delivery
  decisions under an immutable human mandate and actual scoped decision evidence.
  Reject mandate copies, stale decisions and mismatched identity before writes.
- Preserve older deliveries and their approved scope without automatic migration;
  omission of a policy in a new plan stores Ship with a human owner.
- Include the policy module and native Story schema in portable and adaptive
  packages. Update the website, startup examples and press package together.

The host still verifies actual human authority and agent identity. Separate Epic
closure remains human-owned. This ordinary release adds no new Enigma assessment
or whole-workflow productivity claim.

## 2026-10-18 - AIM release v4.5.0

AIM Graph connects the delivery goal, User Stories, dependent activities and
current evidence in AIM UI and through `/aim graph`.

- Inspect what can start, recorded work, blockers and bounded next assignments
  with role skills, file responsibility and expected proof.
- Keep source-bound activity attempts in the existing ledger. Reject obsolete
  sessions, changed prerequisites, conflicting ownership and exhausted capacity.
- Mark affected work and dependants stale when source or proof changes; retain
  earlier attempts and show diagnostic graphs when native evidence is invalid.
- Preserve keyboard focus and graph reading position during polling, with a
  responsive mobile layout and read-only browser controls.
- Use the name AIM UI consistently across the interface, website and press copy.
- Ship the complete Graph module, view and schema dependencies in portable and
  adaptive installations. Existing deliveries need no automatic migration;
  use the updated AIM helper for deliveries with an optional execution plan.

Native gates and user acceptance retain their meaning. This release adds no
new Enigma assessment or whole-workflow productivity claim.

## 2026-10-18 - AIM release v4.4.0

Publish AIM 4.4 as an ordinary release and the latest GitHub Release.

- Preserve relevant quality goals, measure the first working core and let failed
  observations direct correction before delivery can finish.
- Use a separate Reviewer for consequential core checks and final material review.
- Reuse maintained product-route maps and executable checks of real user flows.
- Share generalized, searchable lessons between local AIM projects during normal
  planning, review and diagnosis. Retire manual `reflect` and `reflect-all` workflows.
- Reuse compact receipts, project knowledge and current evidence with less routine
  administration. Preserve user-owned acceptance and existing runtime contracts.
- Align the public skill, website, press package and release assets on version
  4.4.0. Present Luna with and without AIM as the primary retained comparison.

Historical release candidates and frozen Enigma results retain their original
versions and evidence. This release does not create a new Enigma assessment.

## 2026-10-18 - AIM release v4.4.0-rc.12

Release preparation for the v4.4.0-rc.12 prerelease. The frozen RC11 package
and its Enigma product are unchanged. This candidate has no new Enigma run.

- Synchronize product, installation, adapter and press guidance with the current
  method. Present AIM in plain language; keep exact versions in technical metadata
  and attributed evaluation evidence.
- Use the install manifest's intent-first command in both readiness receipts and
  post-install guidance. Keep the portable one-command setup and optional reviewed
  adaptive installation distinct.
- Update the Enigma overview with all retained runs and the 96.5/100 assessed
  product result, including unfinished native delivery, missing evidence, resource
  measurements and unchanged manifest targets.
- Enforce the published raw-observation object bounds in the dependency-free
  schema validator; preserve the same runtime limits and historical contracts.
- Validate public evidence against its own measured version, independently of
  the current product version. Export every canonical public schema and classify
  prerelease tags explicitly in the release workflow.


## 2026-10-18 - AIM release v4.4.0-rc.11

Local release candidate; not published externally.

- For an unproved material core oracle, the coordinator obtains one bounded early reference/variant challenge from the same separate Reviewer before costly expansion, without waiting for all performance goals. Reuse existing evidence and final review; no new gate, schema, report or approval.
- Freeze literal independent expected outputs/states in the existing quality check and let the reusable real-entry verifier compute actual values. Failed measurements are recorded observations, not a quality pass.
- The bounded RC9-F1 repair and verification remain isolated diagnostic work. Frozen RC9/RC10 packages, historical scores, original quality requirements and global installation are unchanged; general agent reliability and product superiority remain unproved.

- Optionally freeze JSON pointer/array-length observations in existing quality checks; derive values from retained raw results and reject envelope overrides. Keep historical raw references integrity-checked and bound active raw cache memory. Legacy approved scopes remain compatible.
- Verify raw-result consumption, history integrity and cache bounds with focused native controls and separate review. These checks do not authenticate result producers or establish general prevention benefit.

## 2026-10-17 - AIM release v4.4.0-rc.10

Local release candidate; not published externally.

- Retire `reflect` and `reflect-all` as ordinary workflows and remove them from normal command lists. Keep small, explicitly retired read-only compatibility routes so an older instruction cannot restart repository sweeps or reporting rituals.
- Use ordinary agent-driven learning at intent/planning, material review and unexpected-failure diagnosis. Share a new verified reusable correction using existing proof; no manual collection command, background scan or additional closure task.
- Preserve independently confirmed evaluation failures as generalized learning even before a correction exists. Clearly distinguish an observed failure, proposed prevention and verified correction; merge repeated mechanisms rather than copying every failed assertion. Keep expected benchmark answers and raw private evidence at their origin.
- Let AIM maintainers turn supported failure mechanisms into appropriate executable controls or verification guidance through normal reviewed changes. A recalled card, source fingerprint or passing focused check does not establish prevention benefit.

The frozen RC9 package and Enigma result remain unchanged. This candidate does not establish better Enigma quality, either whole-workflow administration target or manifest completion. Compatibility contracts remain unchanged; no active delivery migration, external publication or automatic update of other project installations is performed.

## 2026-10-17 - AIM release v4.4.0-rc.9

Local release candidate; not published externally.

- Use one shared local learning registry across AIM projects. Recall from sanitized tasks or symptoms, phase and technology, without known tags. Return at most three advisory cards with match reasons and five topic suggestions; mark weak relevance honestly.
- Contribute generalized lessons after verified reusable corrections, using existing proof. Keep raw evidence and paths in the originating repo; store only an evidence fingerprint and opaque origin. Correct or withdraw with atomic revision checks and retained history; exact retries do not duplicate entries.
- Connect recall to new intent/planning, material review and unexpected-failure diagnosis. Reuse unchanged answers and avoid per-file, status, role-switch or closure rituals. A sharing failure cannot undo a confirmed local validation.
- Keep bounded lexical search, synonym terms and SQLite storage local. No background repository scans, query logs, server, network calls or extra model invocation. The earlier bundled three-pattern lookup remains a fallback.

Source fingerprints and declared review structure do not prove semantic truth, full privacy sanitization, prevention benefit or product acceptance. A targeted cross-repo check is not a new Enigma result or proof of either manifest administration target.

## 2026-10-17 - AIM release v4.4.0-rc.8

Local release candidate; not published externally.

- Prepare the existing version-1 review from a confirmed native review receipt. Reuse frozen scope/source bindings, validate actual supplied identities and preserve explicit findings without writing runtime state or refreshing stale hashes. Formatting an open finding does not approve it.
- Retrieve at most three relevant reviewed error patterns for explicit concern tags. The small bundled pilot covers result/input identity, constraint-search workload selection and method-evaluation activation. It reads no consuming-project data and creates no knowledge-use report.
- Reuse the same selected advice through planning and review. Choose an independent valid witness for a different branching/pruning cost driver; an easy passing workload does not establish completion performance for another family.
- Require coordinator-owned activation evidence before attributing a native evaluation to AIM. Keep product outcomes and method validity separate; missing activation never triggers an automatic replacement run.
- Keep complete reviews above 64 product files within a bounded 256-source limit, consistently across native bindings, quality checks and schema history. Ordinary evidence-reference limits remain unchanged.

Focused checks establish helper boundaries, not product-quality improvement or a benefit from the learning pilot. The manifest's quality floor and both administration targets remain unchanged and unproved for this candidate.

## 2026-10-17 - AIM release v4.4.0-rc.7

Local release candidate; not published externally.

- Reuse or build one project-owned product verification entry, with launch, instance/build checks, actual user interaction, raw proof and owned-resource cleanup. Put the command in the existing quality plan and keep a small user-route map in maintained product knowledge.
- Give Dev and the separate Reviewer the same reusable entry. Choose a consequential counterexample independently; distinguish product failure, tool gaps and stale knowledge. Load the relevant engineering section only when this capability is missing.
- Add a runnable AIM UI planning recipe using the existing native lifecycle, isolated synthetic requirements and a named Playwright browser. Check copied proposal identity, unchanged ledger bytes and stale-selection invalidation; retain raw proof after cleanup.
- Treat missing decisive evidence as a material readiness finding. A copied expected/observed description, a passing startup or a recipe name is not proof of working product behavior.

Product improvement and whole-workflow administration savings require actual evidence. A candidate version or focused helper check does not complete the manifest. The historical quality and cost targets remain unchanged.

Compatibility: backlog1.0/runtime2.0/state1.0/package21 are unchanged. No new gate, required process database or migration of approved history is introduced.

## 2026-10-17 - AIM release v4.4.0-rc.6

Local release candidate; not published externally.

- Consume the existing structured review at native Story validation for new plans. Bind it to the exact approved scope and full declared product source set; reject conflicting reviewer/implementer declarations, stale or missing coverage and open material findings before committing. Material review has no unavailable-review waiver; nonmaterial self-review must be justified in the frozen plan.
- Reuse the containing invocation's safe source reads for review checks. No new command, report, helper round or approval gate is added. Declared identities remain unauthenticated; structural checks do not prove execution or semantic completeness.
- Shorten the Story contract and entry while retaining scope, quality, authority, recovery and acceptance rules. Load only relevant companion sections for unresolved questions and reuse shared rules across role changes.
- Preserve historical scopes and accepted source snapshots without migration. Label older plans' unassessed review structure explicitly.

The frozen RC5 Enigma result remains 83.25/100 against the required 93.5, with material defects. This bounded correction has no new full product result. Whole-workflow savings, product quality and manifest completion remain unproved; the targets are unchanged.

Compatibility: backlog1.0/runtime2.0/state1.0/package21 are unchanged. New plan requirements do not rewrite approved history.

## 2026-10-17 - AIM release v4.4.0-rc.5

Local release candidate; not published externally.

- Add optional compact quality evidence bound to the exact approved scope. Resolve repeated workload labels by check/goal ID while retaining actual source bindings, explicit numeric units and raw observations. Expanded historical reports remain valid.
- Allow the same final quality evidence to carry existing criterion/Epic coverage for reuse at the existing gates. No automatic coverage, new command, approval gate or mandatory reporting step is added.
- Honor explicit quality scope/source context in both criterion input forms. A delivery context cannot establish broader Epic coverage; older unscoped evidence remains supported.
- Name missing and mismatched observation keys in the existing failure receipt, avoiding helper-source searches for a misspelled field.
- Review original requirements against input rejection rules and unrequested bounds before relying on a passing selected KPI. Preserve scope and representative work rather than weakening checks to fit the implementation.

The frozen RC4 Enigma result remains 86.25/100 against the required 93.5. This correction has no new full product result and does not establish whole-workflow administration savings or completion of the manifest.

Compatibility: backlog1.0/runtime2.0/state1.0/package21 are unchanged. Frozen scopes and evidence are not migrated.

## 2026-10-17 - AIM release v4.4.0-rc.4

Local release candidate; not published externally.

- Link applicable failure cases, non-default modes, result validity and workload families to existing quality checks. Declared cases require current observations at their verification stage; independent review judges the selection against the requirements.
- Require new performance checks to establish correct, complete results on the timed workload, with matching context for every linked numeric goal. Timed families must also be covered by result validity.
- Reuse the quality assessment returned by `measure` as the next action. Return the active role and its instruction path in the same receipt, avoiding another quality read and eager loading of later roles.
- Read historical plans unchanged and identify their unassessed case coverage. No new report, storage file or approval gate is introduced.

The frozen RC3 Enigma result remains 82.75/100 against the required historical 93.5. Its material search defect and performance gaps remain evidence that the manifest goal is unfinished. This candidate has no new full Enigma result or observed whole-workflow savings.

Compatibility: backlog1.0/runtime2.0/state1.0/package21 are unchanged. `caseCoverage` and concrete timed-workload result observations apply to new plans; frozen historical scopes and authority are not migrated.

## 2026-10-17 - AIM release v4.4.0-rc.3

Local release candidate; not published externally.

- Require an explicit primary-result latency decision in new quality plans, linked to an early core performance goal or a reasoned non-applicability decision. Cancellation alone cannot stand in for complete computation latency.
- Preserve older scopes without migration and expose missing primary-result assessment as legacy coverage. Reuse the existing checks, raw measurements and source bindings; no additional report or approval stage.
- Make stdin the first command example, retain confirmed receipts for final handoff, and route only the active role instead of presenting all role files as a reading list.
- Add applicable input-domain normalization counterexamples to planning/review guidance without prescribing an Enigma implementation or external test answers.

The frozen RC2 Enigma result remains 91.0/100 against the required historical 93.5, with a Unicode search defect and slow complete workloads. This correction has no new full Enigma result; the one-build mandate is exhausted. Do not claim manifest completion or whole-workflow cost savings from native checks alone.

Compatibility: backlog1.0/runtime2.0/state1.0/package21 are unchanged. `primaryResult` is required for new plans; existing plans remain readable with unchanged scope and authority. Exact semantic applicability remains an independent review responsibility.

## 2026-10-17 - AIM release v4.4.0-rc.2

Local release candidate; not published externally.

- Require a frozen quality plan for new deliveries, with criterion/shared requirement coverage, justified numeric applicability, early core verification and actual delivery journeys.
- Preserve failed measurements and correction responses; reject missing, failed, mismatched or stale evidence at the relevant transition. Keep historical scopes compatible without migration.
- Share safe evidence reads and source fingerprints across the entire mutation, verify change stamps before commit and return confirmed mutation receipts without another copy of the plan.
- Load the portable method by intent and phase; reuse current context and independent evidence through review and closure. Existing-trace inspection separates observable tool work from unknown model/filesystem time.

Compatibility: product backlog1.0, runtime2.0, state schema1.0 and portable package format21 remain unchanged. CLI mutations with `--compact` now return `view: receipt` with phase/scope/binding digests; `status --compact` retains current requirements. Full mutation output and Python API results remain available. No active data migration or user acceptance is performed by install.

Validation: targeted native checks and independent material review; prior small CLI observation demonstrates the quality loop within its stated scope. General quality/Usage gains and the final Enigma outcome require their actual evidence; no superiority claim is made by this candidate.

## 2026-10-15 - AIM release v4.3.0

- Assign Epic intent, scope, quality and product priority to PO; assign Story creation, criteria and coherent increment delivery to TDO.
- Preserve the full delivery commitment across sessions. Let TDO sequence or parallelize work within existing authority, with early checks and integrated review rather than a complete gate cycle per Story.
- Clarify cumulative resource and scope boundaries. Routine defect correction and bounded investigation proceed within authority; complexity does not automatically change priority, model, cost profile or agent count.
- Require observable product-quality goals, correction of material in-scope defects and useful, accurate copy in context. Remove redundant slogans and heading levels while preserving accessibility and appropriate personality.
- Align native roles, adapters, Control handoff prompts and the generated portable skill; make startup experiments conditional on unresolved uncertainty.
- Make the coherent increment the default AIM UI view, with visible selected Stories, criterion evidence, separate plan approval and user acceptance, blockers and the next action. Preserve recorded scope order without treating product priority as execution order.
- Align planning, roles, accepted history and navigation with the increment model; remove redundant headings and slogans and correct approved-scope cancellation guidance.

Compatibility: product backlog `1.0`, runtime `2.0`, state schema `1.0`, installer manifest `1.0` and portable package format `21` are unchanged. No migration is required. Update the installed skill and reload its session to use these instructions.

Known limitations: approved Story-scope replanning is not supported by the CLI. Block preserves the commitment; rework preserves its scope; cancellation applies only before approval. Instructions and existing delivery/delegation checks do not meter total agent expenditure. No new product comparison establishes an end-product quality gain for this release. AIM UI remains Beta.

## 2026-10-13 - AIM patch release v4.2.1

- Rename the ambiguous public-package provenance member from `sha256` to `sourceSha256`, making clear that it fingerprints the canonical source rather than the transformed package output.
- Document how deterministic regeneration and byte comparison establish generated-package integrity without an impossible self-referential manifest checksum.
- Add regression coverage for the provenance shape and the intentional difference between canonical and generated `SKILL.md` bytes.

Compatibility: product backlog `1.0`, runtime `2.0`, state schema `1.0` and installer manifest `1.0` are unchanged. Portable package revision is `21`. No data migration is needed; package-metadata consumers should read `sourceSha256` for canonical source provenance.

## 2026-10-12 - AIM release v4.2.0

AIM 4.2 adds guidance for continuing authorized work and handling necessary questions across sessions.

- Continue within current assignment authority, reuse applicable answers, and inspect original instructions and chronology before reusing a mandate. A completed delivery's approval does not authorize a later assignment; valid same-assignment authority survives interruption.
- Present necessary independent questions with the recommendation first, preserve free text and defer dependent choices. Bind explicit replies to their exact presentation and reject stale or conflicting receipts.
- Distribute the shared interaction contract and optional pure question helper through every AIM entry route. The helper writes no decisions and grants no acceptance.
- Keep legacy cleanup compatible with external source citations without reading or deleting outside the project; preserve safely contained current evidence references.
- Retire the old AIM 3 campaign logo, conceptual Beta illustration and Portfolio Auto video/poster from current publication; retain their Git provenance and the real User Stories board capture.
- Ignore generated local output and document evidence retention and recoverable cleanup. Preserve historical benchmarks, compatibility contracts and acceptance sources.

Compatibility: product backlog1.0, runtime2.0, state schema1.0 and installer manifest1.0 are unchanged. Portable package revision is20. No data migration is needed; update the installed skill and reload its session after updating.

Validation: native regression tests, isolated installed-package checks, independent review and three fresh Astra/high synthetic chronology scenarios. The frozen release candidate passed 607 native tests, independent review, publication validation and isolated installation checks for Codex, GitHub Copilot and Claude Code. Synthetic observations do not prove general efficiency gains, reliable live-history recovery or production publication safety. No new persistent decision engine is introduced; AIM UI remains Beta.

## 2026-10-12 - AIM website patch release v4.1.1

- Explain how a product intent becomes planned, reviewed increments with repository-aware agents, Localities and project-specific skills.
- Put copyable terminal and coding-agent installation instructions next to a prominent AIM logo.
- Bring the bounded GPT-6 Luna / AIM 3.2 comparison near the top of the page, retaining its source and test conditions.
- Show the real desktop AIM Control Kanban board with labelled example data and introduce code-aware discussion through AIM Discuss.
- Simplify the page structure and improve keyboard, narrow-screen and no-JavaScript installation access; validate screenshot attribution and historical evidence during publication.

Compatibility: runtime behavior, commands, schemas and installation contracts are unchanged. This is a website and publication-validation update. No migration is required; existing AIM installations continue to work.

Validation: independent review, responsive browser checks, clipboard/fallback/keyboard/no-JavaScript checks and repository release gates. The full release gate runs against the tagged source before publication.

Known limitations: the Kanban capture uses illustrative project data; open the full-size image for fine detail. The Enigma comparison is historical AIM 3.2 evidence, not a new benchmark or a guarantee for every model or project. AIM UI remains Beta.

## 2026-10-12 - AIM 4.1 feature release v4.1.0

- Use the current product backlog across Delivery control, Discuss, Portfolio, AIM Data, People & agents and accepted delivery history.
- Prepare cross-Epic delivery proposals from ready Stories with current scope and explicit chat handoffs; stale selections are cleared before reuse.
- Show current roles, acceptance evidence and delivery counts without mixing historical workspace data into product metrics.
- Preserve reading position, keyboard focus, expanded evidence and drafts during background updates; render only the active view and fit narrow screens.
- Offer optional Legacy workspace cleanup when opening a Control room. Preview an exact inventory, require user consent, preserve current Stories and referenced evidence, and delete classified older data without an archive copy. Changed inventories and unsafe paths are rejected; partial failures are reported honestly.
- Remove the obsolete Connection guide and modernize discussion examples and context for AIM 4.

Compatibility: product backlog version `1.0`, legacy runtime contract `2.0`, runtime-state schema `1.0` and installer manifest `1.0` are unchanged. The portable package revision is `19`. No automatic migration or deletion runs during installation, UI opening or polling.

Migration: update the installed AIM skill, reload the skill session and restart AIM UI. Adaptive installations use `/aim upgrade`. Older workspaces remain available unless their removal is explicitly requested; current evidence stored in an older workspace is retained.

Validation: independent review of all Control room and cleanup changes, native regression tests, fault-injection cleanup checks, a shipped-package CLI journey, and browser journeys including polling stability, all seven views and responsive layouts. Full release gates run against the tagged source before publication.

Known limitations: AIM UI remains Beta. Story actions prepare chat proposals; connected direct dispatch remains limited to legacy controls. Cleanup requires safe directory-relative filesystem operations; unsupported platforms fail before deleting files. Recorded role responsibility is not live agent telemetry.

## 2026-10-12 - AIM 4 major release v4.0.0

**Intent becomes requirements. User Stories become the work on the board.**

- Start from an ordinary-language intent. PO identifies Epics and owns User Stories, value, acceptance criteria and priority; TDO contributes refinement and delivery planning.
- Give Stories stable identities, personas, needs, benefits and numbered acceptance criteria independent of any delivery.
- Select Stories from multiple Epics for one delivery, preserving selection order and approved requirement snapshots. An increment is the working result; a Sprint is an optional timebox.
- Require independent review, validation and complete Story criterion evidence before user acceptance. Closing an Epic remains a separate evidence-backed decision.
- Open AIM UI on User Stories with cross-Epic filters and meaningful card movement. Preserve earlier runs in Delivery control and history without inferring Stories or widening previous approvals.
- Introduce the AIM 4 website and press identity, with copyable Terminal and AI-agent installation instructions in the first viewport.
- Preserve AIM UI reading position, keyboard focus and panel scroll during background status updates.
- Provide a headless Story lifecycle and atomic product backlog with stale-update protection. Ship the helper, schema and method through both portable and adaptive distribution.

Compatibility: the new product backlog is version `1.0`; the legacy runtime contract `2.0`, state schema `1.0` and installer manifest `1.0` remain supported. The portable package revision is `18`. New intent-first work uses the Story lifecycle; existing Epic/Portfolio runs retain their original authorities.

UI remains Beta. Story actions prepare chat intents; the existing connected execution bridge applies to legacy delivery controls. Historical AIM 3 evaluation results are not evidence of AIM 4 performance.

See [the User Story contract](docs/workflow/user-stories.md) and [the AIM 4 feature guide](docs/features/aim-4-user-stories.md).

## 2026-10-04 - AIM 3.2 patch release v3.2.1

- Preserve bounded RnDAIM proposal identity, digest, evidence IDs and source path on planning backlog candidates; show source IDs in the read-only planned Epic card.
- Leave identical reimports byte-for-byte unchanged. Reject conflicting source identities without changing the backlog or active runtime.
- Keep source-less candidates valid, align backlog read limits across import, UI and activation, and reject unsafe source paths in both helper and schema.

Compatibility: backlog contract remains `1.0`, runtime contract `2.0`, runtime-state schema `1.0` and public skill package format `17`. No runtime-state migration is required. Import does not activate an Epic or grant PO authority.

Validation: 503 regression tests on the feature commit, independent review, release validator, generated skill and official CLI checks, plus a representative generated CLI and local browser journey using RnDAIM proposal `P-20261004-002`. Final release-commit validation and global installation are separate checks.

Migration: update the global skill from the verified release source between jobs, reload Codex sessions that use AIM, and restart active AIM UI instances. Retain the previous package for rollback.

## 2026-09-30 - AIM 3.2 feature release v3.2.0

**Fewer approvals. Clearer next steps.** AIM 3.2 brings direction and first-plan approval together, then delivery acceptance and verified Epic closure together. A straightforward single-Increment Strict Epic has two ordinary decision moments, with the same review and whole-Epic verification requirements.

- Present the Epic goal, first Increment, remaining work and risks before a combined start decision.
- Prepare the whole-Epic recommendation before offering delivery acceptance. Users can accept only the Increment, or also approve the explicitly offered close, continuation or scope split.
- Plan the next Increment after accepted continuation; Strict still requires approval of its plan before implementation.
- Share versioned proposals and next-step information across chat, CLI and AIM UI.
- Register decisions with immutable receipts, a workspace process lock, an atomic state commit and idempotent recovery from interrupted calls.
- Check closure readiness without fabricating acceptance; reject changed proof, changed product inputs and stale proposals.
- Preserve committed acceptance, legacy gate semantics and bounded Auto/Portfolio authority.
- Fix Continue so saved pauses and blockers take precedence over change requests, and an accepted split leads to its recorded work rather than another request for the same disposition.

Compatibility: runtime contract `2.0`, runtime-state schema `1.0` and installer manifest `1.0` remain unchanged. The generated public skill package revision is `17`. Runtime-schema decision fields are optional; existing runs and gate responses retain their original meaning.

Validation: 497 regression tests, including two connected headless CLI scenarios using isolated fixtures and fresh processes; the external review's two reproduced Continue issues are covered by regression tests. Release gates also check generated package integrity, official skills CLI discovery/installations, documentation, engineering evidence and deterministic publication artifacts.

Migration: run `npx skills update agile-iteration-method --yes`, reload the skill session and restart AIM UI. Adaptive installations use `/aim upgrade`. No runtime-state migration is required; older approvals never silently acquire combined-decision authority.

Known limitations: end-to-end runtime savings and user understanding have not yet been measured through real coding-agent sessions. The local registration microbenchmark measures only the helper function, not the full agent turn. Native execution and specialist support depend on the host; AIM UI remains Beta. Review and whole-Epic verification remain required. See [the combined-decision contract](docs/workflow/streamlined-decisions.md) and [implementation evidence](docs/plans/streamlined-aim-implementation.md).

## 2026-09-29 - AIM 3.1 feature release v3.1.0

- Add validated project-specific role skill bindings and provisional requirements-based skill suggestions.
- Add adaptive activity allocation with ownership/dependency checks and separate review for material changes.
- Bind review evidence to the actual changed files and preserve explicit self-review/unavailable exceptions.
- Make calibration scope, knowledge freshness and contradictions explicit; preserve prior evidence across updates.
- Fix packaged installation/recovery dependencies and strengthen real profile/skill validation.
- Accept mixed startup timing as a separate setup category without hiding it from total time.
- Strengthen targeted mutation-recovery checks and proportionate review guidance.

Compatibility: runtime contract `2.0`, runtime-state schema `1.0` and installer manifest `1.0` remain unchanged. The generated public skill package revision is `16`. Existing user acceptance and workspace ownership remain unchanged.

For users returning from early 3.0, this release also includes the accumulated AIM UI improvements to startup, preserved work, action tracking and verified recovery status. Shared saved state across supported tools, read-only Discuss and reusable repository knowledge remain core AIM capabilities.

Validation: 472 regression tests; isolated official skills CLI installations; generated package, documentation, engineering evidence, product coherence and publication checks; independent development review and release recheck.

Migration: run `npx skills update agile-iteration-method --yes`, reload the skill session and restart AIM UI. For an adaptive installation, use `/aim upgrade`. No runtime-state migration is required. Moving between tools requires AIM and access to the same current repository and saved state in the next tool; host chat memory is not transferred.

Known limitations: native agents depend on host support and permissions; AIM UI remains Beta and interrupted execution can still require explicit continuation. The earlier data comparison measured 59% less peak RAM and 12% shorter runtime in the generated program, but development took longer and both products retained a behavior defect. It used a pre-3.1 candidate and does not establish general superiority. See [evaluation notes](docs/features/aim-3.1-evaluation.md).

## 2026-09-27 - AIM 3 patch release v3.0.8
- Preserve readable Kanban work when a sibling workspace or portfolio catalog
  is damaged. Keep uncertain work visible without offering unsafe actions.
- Reconstruct a missing catalog during authorized startup when contained,
  validated workspaces identify an unambiguous catalog; preserve source files
  and reject ambiguous or malformed configured catalogs.
- Persist action tracking across page reload and UI restart, verify Start and
  gate results against actual runtime evidence, and prevent duplicate dispatch.
- Separate selected-task configuration, agent activity and verified results.
  Keep working through quiet model intervals instead of aborting after one minute.
- Add source-repository journey measurement tooling and a reproduction guide
  covering product-code latency, interruptions, questions and repair attempts.

Compatibility: runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`12`. Existing gate and closure authority remain unchanged.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, reload the skill session and
restart AIM UI. No checkpoint migration is required. Background execution needs
a Codex CLI compatible with the selected model.

Known limitations: UI process termination may interrupt the agent; saved work
is retained, but explicit continuation can still be required. Ambiguous or
invalid catalogs are not automatically rewritten. One interrupted live CLI
journey reached first product code in 171.491 seconds and required a UI restart
and explicit continuation. Its extra post-acceptance validation request exposed
an evidence-handoff gap. These observations do not establish autonomous recovery
or a general startup performance guarantee.

Validation: 364 regression tests; actual Codex Start, interrupted execution,
restart, same-task continuation and UI acceptance; independent product checks;
public skill CLI, documentation and release publication gates.

## 2026-09-27 - AIM 3 patch release v3.0.7
- Added a unified first-run setup for empty repositories and Roadmap-only
  projects, including the Epic workspace, catalog, candidate link, and Portfolio
  checkpoint.
- Validate generated runtime state before writing using the packaged,
  dependency-free schema validator; roll back published setup files on failure.
- Preserve multiple planned Increments per Epic and execute them sequentially
  under the approved Portfolio snapshot without merging away their scope.
- Keep accepted Increments visible as Done while the next Increment runs, and
  require the last included Increment before Epic closure.
- Guide agents through routine setup without extra user decisions or manual
  checkpoint construction.

Compatibility: runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`12`. Existing approval and closure-evidence requirements remain in effect.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, reload the skill session, and
restart AIM UI. No workspace migration is required.

Known limitations: existing uncatalogued runtime work requires reviewed repair.
Startup validation and rollback do not guarantee recovery from process
termination during a multi-file write. The faster setup does not measure or
guarantee the agent's total planning time.

Validation: 332 regression tests, isolated packaged CLI startup without Python
site packages, generated-package checks, and the release publication gate.

## 2026-09-27 - AIM 3 patch release v3.0.6
- Fixed false checkpoint recovery warnings for empty AIM directories and
  Roadmap-only projects whose runtime work has not started.
- Kept the Kanban board visible and refreshing even when it has no Epics.
- Preserved readable work when another workspace cannot be read, with a brief
  status summary and collapsed diagnostic facts and repair options.
- Retained diagnostics for actual runtime evidence with missing or malformed
  state, and added regression coverage for startup and no-write behavior.

Compatibility: runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`12`. Runtime history and gate authority are unchanged.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI.
No workspace migration is required for this fix.

Known limitations: unreadable or inconsistent saved work remains preserved and
requires a reviewed repair before that work can be displayed. This release does
not automatically migrate checkpoints or start unapproved work.

## 2026-08-30 - AIM 3 patch release v3.0.5
- Separated Gate E Increment acceptance from Epic closure so a POC, fixture,
  mock, synthetic run, or implementation-assisted demonstration cannot silently
  close a Product or Pilot Epic.
- Added an executable closure truth audit with exact acceptance-criterion
  coverage, outcome-class enforcement, explicit counterevidence, structured
  representative black-box results, and a distinct user or Portfolio authority
  decision.
- Bound closure preview/apply to the exact source state, closure JSON, and every
  referenced evidence path, kind, size, and SHA-256; changed, missing, empty,
  traversing, symlinked, oversized, or replayed evidence now fails without a
  runtime-state write.
- Made incomplete closure lead safely to another canonical Done Increment while
  preserving accepted history and removing stale nonterminal closure bindings.
- Required Portfolio terminal completion to revalidate the same closure
  contract, and made release validation inspect modern closure claims in
  catalogued Portfolio workspaces.
- Made AIM UI distinguish verified closure from preserved
  `legacy_unverified` history and contradictory partial or tampered modern
  closure.
- Added adversarial regression coverage for authority-as-proof, mixed-case
  criterion aliases, prose-only `PASS` evidence, implementation-side
  self-attestation, referenced-byte mutation, direct state bypass, and honest
  continuation; the complete suite passes 320 tests.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing completed Epics remain readable; AIM UI labels closure without
the new bindings as preserved but unverified rather than rewriting history.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. New Epic
closures must use the packaged `aim_runtime_contract.py close` preview/apply
flow. Historical workspaces need no automatic migration.

Known limitations: the contract verifies containment, structure, byte identity,
declared performer separation, and consistency. It cannot independently prove
that a human or external system reported truthfully, so Reviewer inspection and
credible falsification remain mandatory.

## 2026-08-29 - AIM 3 patch release v3.0.4
- Resolved an explicit legacy Gate E acceptance index and its single
  authoritative date-prefixed target as one historical AIM UI acceptance.
- Bound index resolution to the requested canonical `DI-*`, one named supported
  target in the same decisions directory, accepted content in both regular
  files, and the same valid timezone-aware acceptance instant.
- Preserved fail-closed behavior for ordinary duplicate decisions even when
  their DI, accepted status, and timestamp are identical.
- Kept missing or malformed targets, mismatched identities or timestamps,
  symlinks, unreadable or oversized evidence, and additional candidates hidden
  with compact diagnostics.
- Verified the original `agenticpipeline` DI-42 history read-only: the Increment
  projects as Done, its duplicate warning disappears, and workspace bytes remain
  unchanged.
- Added exact historical-shape, no-mutation, ordinary-duplicate, and seven
  index-failure regressions plus canonical documentation and generated-package
  parity.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing valid workspaces require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Historical
files are read without rewriting or renaming them. Adaptive installations can
rerun their reviewed preview/apply flow.

Known limitations: index compatibility requires the explicit
`Gate E acceptance index — DI-*` heading and exactly one supported local target.
Arbitrary prose links and genuinely independent duplicate decisions remain
ambiguous by design.

## 2026-08-29 - AIM 3 patch release v3.0.3
- Kept historically accepted Increments in AIM UI Done when their Gate E
  evidence uses the supported date-prefixed filename convention.
- Made canonical `DI-*` identity—not calendar date or card title—the explicit
  correlation key for historical acceptance.
- Bounded compatibility discovery to the workspace decisions directory and the
  legacy numeric or exact date-prefixed DI filename forms.
- Required exactly one content-validated candidate; duplicate, mismatched,
  symlinked, oversized, unreadable, or negative evidence remains fail-closed
  with compact diagnostics.
- Preserved the latest terminal Increment's structured state plus
  `gateEAcceptance` relation as authoritative, without fallback or mutation.
- Added same-day, same-title multi-Increment coverage, ambiguity and mismatch
  regressions, read-only byte checks, product guidance, and generated-package
  parity.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing valid workspaces require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Adaptive
installations can rerun their reviewed preview/apply flow.

Known limitations: unsupported descriptive historical filenames remain
undiscovered unless linked by the authoritative latest-state contract.
Ambiguous duplicate evidence is reported but never renamed or repaired by the
read-only UI.

## 2026-08-29 - AIM 3 patch release v3.0.2
- Made AIM UI identify the exact AIM product release captured when its server
  starts, with consistent lifecycle, health, board, and visible Control room
  provenance.
- Fronted Connected Codex control and its first-time setup while keeping direct
  actions freshness-checked, bounded to the authoritative task, and truthful
  about reviewed handoffs and failure states.
- Turned the large Connected Codex guide into dismissible one-off onboarding
  with a durable browser preference and a compact way to reopen it.
- Taught the complete Portfolio journey from calibration and Discuss through
  explicit Backlog promotion, Roadmap review, immutable mandate approval, and
  bounded sequential delivery.
- Repositioned the public site around current AIM 3 capabilities and promoted
  the approved AIM 3 creativity-and-autonomy campaign mark into the GitHub
  Pages hero without replacing the Portfolio Auto demonstration.
- Added responsive, accessibility, version-provenance, connection-state,
  onboarding, publication-integrity, and generated-package regression coverage.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing AIM 3 workspaces require no migration. Restart AIM UI after
updating so the new server instance captures release `3.0.2`.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then launch `/aim ui` from the
authoritative Codex task. Adaptive installations can rerun their reviewed
preview/apply flow.

Known limitations: direct Connected Codex execution remains limited to eligible
exact Start and Approve actions. Change requests and free-form work use a
reviewed handoff, and attention, permissions, contradictory evidence, or scope
change pause bounded background progress.

## 2026-08-29 - AIM 3 patch release v3.0.1
- Made `/aim discuss [question]` a first-class, read-only command intent across
  Codex, Claude Code, and GitHub Copilot.
- Defined explicit skill selection and plain-language discussion as equivalent
  routes to the same progressively loaded AIM and repository context.
- Kept Discuss outside the delivery loop: it cannot edit source, runtime state,
  Backlog, profiles, durable knowledge, Epics, Increments, or Gate decisions.
- Limited discussion outcomes to recommending one separate explicit promotion
  action that the operator must invoke and review later.
- Reframed AIM UI Discuss as an optional visual entry point to the shared
  command contract instead of the owner of separate behavior.
- Added native Claude and Copilot entry helpers, adapter-parity validation,
  public package coverage, and regression tests.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing AIM 3 workspaces and UI instances require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then start a fresh agent
session. Adaptive installations can rerun their reviewed preview/apply flow.

Known limitations: Discuss is an agent command contract rather than a separate
chat service. Available context depends on the active adapter and repository;
missing optional evidence is reported rather than fetched or invented. AIM UI
still opens a reviewable Codex handoff and does not send it automatically.

## 2026-08-29 - AIM 3 release v3.0.0
- Added a read-only Discuss workspace that prepares reviewable Codex prompts
  from bounded AIM method, repository, runtime, decision, and delivery context
  without starting delivery or changing repository state.
- Added direct background dispatch for exact, currently projected Start and
  Approve actions when AIM UI is bound to the authoritative Codex task.
- Introduced a fail-closed local Codex app-server bridge with ChatGPT-managed
  authentication checks, exact thread binding, busy detection, durable
  idempotency, truthful operation status, and no model or permission overrides.
- Kept change requests in the reviewed composer and made approvals,
  permissions, user input, and MCP elicitation return attention to the operator
  instead of being answered unattended.
- Restricted the browser write surface to one same-origin, size-bounded action
  endpoint that recomputes the board and accepts only a byte-equivalent enabled
  action envelope.
- Synchronized canonical UI, documentation, adaptive installation, generated
  public Agent Skill, and regression coverage for the AIM 3 control boundary.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing valid workspaces require no runtime migration. Direct background
control additionally requires a local Codex installation exposing app-server
and an AIM UI instance launched from the authoritative Codex task.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI from the
authoritative AIM task. Adaptive installations can rerun their reviewed
preview/apply installer flow.

Known limitations: Discuss prepares a prompt but still requires the operator to
review and send it in Codex. Background control supports exact Start and Approve
actions only; request-change text remains a reviewed manual action. The bridge
does not answer approvals, permissions, user-input requests, or MCP elicitation
and does not make AIM UI a second runtime authority.

## 2026-08-29 - AIM 2 patch release v2.9.6
- Made post-Gate-E continuation publish the next Increment, Gate A checkpoint,
  and canonical `gate_b_pending` runtime status as one validated atomic state
  replacement.
- Added a trusted preview/apply continuation command with exact workspace,
  accepted Gate E, plan relation, state freshness, schema, and transition
  coherence checks.
- Prevented the orchestration-only `increment_planning` phase from leaking into
  the canonical runtime contract.
- Made AIM UI present bounded status-only drift as a calm `Status updating`
  work-in-progress card while retaining the observed value for diagnostics.
- Kept the fallback non-authoritative: unknown statuses never enable Gate
  actions, and malformed or compound runtime drift still fails closed.
- Synchronized canonical docs, Codex and portable adapters, the generated public
  Agent Skill, and regression coverage for safe continuation and UI projection.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing valid workspaces require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Adaptive
installations can rerun their reviewed preview/apply installer flow.

Known limitations: the calm UI fallback applies only to a bounded status-only
deviation on an otherwise complete and canonical runtime document. AIM UI
remains read-only, and unsafe or compound drift continues to require explicit
recovery.

## 2026-08-29 - AIM 2 patch release v2.9.5
- Preserved accepted terminal Portfolio history in AIM UI even after its run is
  completed and no longer active.
- Reused the shared terminal-acceptance contract for UI reconciliation so
  state, Gate E, and accepted-decision evidence are interpreted consistently.
- Accepted legacy Markdown evidence whose canonical fields are written as
  bullets without weakening path, identity, size, or terminal-state checks.
- Required new Portfolio completion to resolve exactly one runtime Increment
  plan that explicitly declares the matching Epic.
- Kept state-linked legacy Increment plans without an Epic field visible while
  preventing them from authorizing new Portfolio completion.
- Added regressions for completed-run history, legacy plan and decision formats,
  missing and mismatched plan relations, and catalogued workspace diagnostics.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing accepted legacy history remains readable and requires no
migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Adaptive
installations can rerun their reviewed preview/apply installer flow.

Known limitations: legacy plans without an explicit `Epic:` field are retained
for historical visibility but do not satisfy the stricter evidence required for
new Portfolio completion. AIM UI remains read-only.

## 2026-08-27 - AIM 2 patch release v2.9.4
- Corrected the installer manifest so commands containing colon-space syntax
  are quoted and valid in standard YAML parsers.
- Made the package-local YAML reader reject ambiguous unquoted colon-space and
  terminal-colon scalars instead of accepting content the installer cannot
  safely interpret across YAML implementations.
- Added regression coverage for the canonical installer manifest, generated
  public skill payload, and invalid ambiguous scalar forms.
- Replaced version-bearing release artwork with one selected existing,
  versionless AIM image while keeping the exact release version in accessible
  text, HTML metadata, manifests, and release documentation.
- Added publication checks that require the brand artwork inventory to remain
  explicitly versionless.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`11`. Existing installations and workspaces require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun their reviewed preview/apply installer flow.

Known limitations: AIM UI remains read-only. The release version is deliberately
not embedded in brand-image pixels and must be read from the surrounding page,
accessible description, metadata, or manifest.

## 2026-08-27 - AIM 2 patch release v2.9.3
- Added one shared executable terminal-acceptance contract for Portfolio Auto
  completion and AIM UI evidence projection.
- Made Portfolio completion revalidate the catalogued workspace, candidate
  identity, Backlog runtime link, canonical terminal state, PO ownership, Gate
  E checkpoint, and linked accepted decision before mutating the run ledger.
- Restricted Portfolio checkpoints to canonical runtime states plus the explicit
  `activation_pending` transition.
- Prevented terminal-looking work without validated Gate E evidence from
  entering Recent Deliveries, Closed Increments, or accepted totals.
- Replaced broad completed-candidate reconciliation warnings with the exact
  failed relation predicates.
- Prevented catalog repair from retiring candidates referenced by a current,
  non-archived Portfolio run.
- Added regressions for stale Gate D state, missing runtime and acceptance
  evidence, mismatched candidate identity, catalog symlink substitution, and a
  healthy multi-candidate Portfolio.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, and installer manifest remains `1.0`. Public skill package format
advances from `10` to `11` because the package gains the shared trusted
`aim_runtime_contract.py` helper. Existing valid workspaces and accepted
evidence require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Adaptive
installations can rerun their reviewed preview/apply installer flow to receive
the synchronized terminal contract and UI payload.

Known limitations: existing incomplete or contradictory historical evidence is
reported but never rewritten automatically. Catalog repair remains an explicit
reviewed operation, and AIM UI remains read-only.

## 2026-08-27 - AIM 2 patch release v2.9.2
- Removed the lifetime 16-workspace ceiling from Portfolio startup, shared
  activation preflight, catalog repair, JSON Schema validation, and AIM UI.
- Made `maxActiveEpics` the sole concurrency/admission capacity control so
  retained closed workspaces remain visible and traceable without blocking new
  Epic activation.
- Preserved fail-closed catalog safety through bounded payload and path sizes,
  containment, symbolic-link rejection, identity uniqueness, state validation,
  stale-digest checks, and rollback-safe publication.
- Made AIM UI report active capacity separately from total retained workspace
  history and retain its 1 MB pre-parse catalog bound.
- Added transactional 17th-workspace and 100+ retained-history coverage plus
  large-catalog UI, repair, schema, package, and active-capacity regressions for
  GitHub issue #8.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`10`. Existing Portfolio catalogs and retained workspaces require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Adaptive
installations can rerun their reviewed preview/apply installer flow to receive
the synchronized activation, startup, repair, and UI payloads.

Known limitations: catalog payloads remain bounded to 1 MB and each workspace
must still pass current state and containment validation. The read model is
validated with more than 100 retained workspaces; exceptionally large histories
may benefit from future pagination or indexed projection.

## 2026-08-26 - AIM 2 patch release v2.9.1
- Bound AIM UI process reuse to a protocol version and deterministic payload
  fingerprint covering the launcher, backend, and served frontend assets.
- Made AIM UI report verified incompatible processes as stale and safely replace
  only the exact repository-bound instance, preserving runtime and acceptance
  evidence throughout the lifecycle transition.
- Added one shared repository-bound activation preflight for Start Epic, AIM UI
  Roadmap eligibility, Portfolio snapshot construction, and run creation.
- Excluded candidates with allocated Epic identities, workspace collisions,
  stale Backlog authority, capacity conflicts, or contradictory runtime links
  from Portfolio mandates while keeping them visible with actionable reasons.
- Revalidated the exact activation snapshot and Backlog bytes immediately before
  Portfolio run creation so changed admission fails closed without a partial
  run checkpoint.
- Added lifecycle, payload-compatibility, activation, traversal, symbolic-link,
  collision, freshness, replay, capacity, and concurrent-change regression
  coverage for GitHub issues #5 and #7.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, and installer manifest remains `1.0`. Public skill package format
advances from `9` to `10` because the package gains the shared trusted
`aim_activation.py` runtime helper. Existing workspaces, Backlog files, and
accepted evidence require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Adaptive
installations can rerun their reviewed preview/apply installer flow to receive
the synchronized activation helper and payload-compatible lifecycle control.

Known limitations: stale-process replacement requires exact live repository,
instance, and PID identity. When that identity cannot be verified, AIM removes
only stale metadata and never signals the named process. Rejected Roadmap
candidates remain visible planning evidence and require operator correction or
retirement before they can enter a Portfolio mandate.

## 2026-08-26 - AIM 2 minor release v2.9.0
- Added `/aim repair-catalog <candidate-id>` as a first-class reviewed recovery
  command across canonical, portable, Codex, GitHub Copilot, and Claude
  surfaces.
- Added a trusted package-owned preview/apply helper that binds the exact
  candidate, Epic, runtime Increment, non-root workspace, checkpoint, Gate E
  evidence, and source hashes before mutation.
- Made approved repair archive the workspace unchanged, remove its active
  catalog entry, retire only the matching runtime-linked Backlog record, and
  publish bounded audit evidence as one rollback-safe operation.
- Added fail-closed handling for stale or ambiguous authority, root and escaped
  workspaces, traversal, symbolic links, oversized workspace trees, destination
  collisions, mismatched acceptance, and concurrent workspace replacement.
- Added exact rollback coverage for every handled publication checkpoint plus
  installer, adapter, command-contract, and generated public-skill regression
  coverage.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, and installer manifest remains `1.0`. Public skill package format
advances from `8` to `9` because the package gains the trusted
`aim_catalog_repair.py` runtime helper. Existing workspaces and Backlog files
are never repaired or rewritten without an explicit reviewed preview and apply
approval.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun their reviewed preview/apply installer flow to receive the catalog-repair
helper and synchronized native adapter surfaces.

Known limitations: rollback is exact for handled failures. Abrupt process or
operating-system termination between filesystem operations has no durable
crash journal. The helper repairs one reviewed relation at a time, does not
infer repair intent, and never gives AIM UI write authority.

## 2026-08-25 - AIM 2 patch release v2.8.1
- Prevented Backlog records that already carry `runtimeIncrementId` from being
  synthesized as new Planned Epics when their exact runtime workspace is absent
  from the active Portfolio catalog.
- Removed Start Epic actions from unresolved runtime-linked history while
  preserving ordinary candidates without runtime authority as activatable work.
- Added identity-rich, read-only diagnostics containing candidate, Epic, and
  runtime Increment IDs so archived or catalog-drifted relations fail closed
  without rewriting history.
- Added regression coverage for archived runtime, mismatched runtime, valid
  catalogued runtime, genuine planning candidates, and the GET/HEAD-only UI
  boundary.
- Synchronized the canonical read model, public documentation, adapter contract,
  and generated public Agent Skill payload.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`8`. Existing Backlog and workspace files require no migration and are never
rewritten by AIM UI.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`, then restart AIM UI. Adaptive
installations can rerun their reviewed preview/apply installer flow.

Known limitations: unresolved runtime-linked records are intentionally excluded
from activation and surfaced for reviewed history or catalog repair. AIM UI does
not search archives, infer acceptance, or re-register workspaces automatically.

## 2026-08-23 - AIM 2 minor release v2.8.0
- Separated active Epic prioritization from accepted delivery history in AIM
  UI. Recent Deliveries now retains the ten latest validated Increments in
  stable acceptance order with parent-Epic identity, evidence details, complete
  history navigation, and safe follow-up proposals.
- Removed closed Epics from the row-bound Delivery flow without hiding their
  accepted Increments or fabricating runtime work from Backlog metadata.
- Made normal `/aim start` Portfolio-aware before its first write. New Epics use
  dedicated contained `.aim/portfolio/<EPIC-ID>/` workspaces, current Gate and
  `DI-*` contracts, atomic catalog registration, and board-read-model
  verification before success is reported.
- Added fail-closed validation for catalog shape, declared runtime contracts,
  identity collisions, stale preview digests, capacity, traversal, symlink
  swaps, and bounded publication failures with rollback and no root checkpoint.
- Added explicit read-only AIM UI and validator diagnostics for orphaned,
  invisible, or legacy checkpoints, including exact Epic identity, state path,
  failed relation, contract drift, and safe next action.
- Synchronized canonical workflow, Codex, Copilot, Claude, portable adapters,
  installer payloads, public Agent Skill, website branding, and release artwork
  around the AIM 2.8.0 contract.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, and installer manifest remains `1.0`. Public skill package format
advances from `7` to `8` because the package gains the trusted `aim_start.py`
runtime helper. Existing accepted workspaces remain readable and are never
rewritten automatically.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun the reviewed preview/apply installer flow to receive the Portfolio-aware
start helper, read-model 8.0, and updated UI assets. Existing orphaned or legacy
checkpoints require a separate explicit migration or catalog-repair decision.

Known limitations: AIM UI remains read-only. Multi-file workspace/catalog
publication uses staging, freshness checks, verification, and bounded rollback;
a process-level interruption is surfaced as explicit preparing, orphaned, or
contradictory state rather than silently treated as accepted work. Existing
orphaned checkpoints are diagnosed but never automatically migrated.

## 2026-08-23 - AIM 2 patch release v2.7.2
- Made the post-Gate-E PO disposition assessment mandatory: PO now evaluates
  the Epic goal, acceptance criteria, accepted evidence, non-goals, and
  remaining gaps before recommending exactly one of `close`, `continue`, or
  `split`.
- Required a visible rationale and remaining-scope consequence instead of
  returning an undirected continuation-or-closure choice to the user.
- Preserved ordinary Strict and Auto authority with the user; a PO
  recommendation cannot itself close an Epic or begin another Increment.
- Made resume from `done_increment_accepted` repeat the PO assessment before
  any mutation, preventing a restarted run from skipping directly to TDO or
  Epic closure.
- Kept Portfolio Auto sequential by recording the same recommendation before a
  separately revalidated bounded mandate authorizes eligible closure.
- Synchronized canonical workflow, working-state boundaries, Codex, Copilot,
  Claude, bounded PO specialists, and the generated public Agent Skill, with
  cross-surface regression enforcement.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`7`. Existing accepted-Increment checkpoints remain readable and require no
migration; resume now supplies the required PO recommendation.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun the reviewed preview/apply installer flow to receive the aligned native
adapter and PO-specialist contracts.

Known limitations: the recommendation is derived from canonical Epic and
accepted evidence on each resume rather than stored as a new runtime-state
field. Ordinary users must still explicitly decide the Epic disposition.

## 2026-08-23 - AIM 2 patch release v2.7.1
- Preserved completed Portfolio Epics on Delivery flow while they own one of
  the latest three accepted Done Increments, preventing accepted outcomes from
  disappearing during the next Epic handoff.
- Added an explicit read-only transition projection for
  `next_activation_pending`, `activation_pending`, runtime-active, and
  contradictory Portfolio checkpoints.
- Reconciled Portfolio run, Backlog `runtimeIncrementId`, catalogued workspace,
  candidate identity, active Increment, runtime status, and Gate E evidence;
  incomplete or mismatched relations now fail closed with a named issue.
- Kept the next candidate Planned until canonical runtime linkage validates and
  disabled UI activation proposals while Portfolio Auto owns or cannot safely
  reconcile the approved snapshot order.
- Added the two-Epic JonasWorkOS regression, interruption/reload checks,
  partial-relation and corrupt-checkpoint coverage, and synchronized canonical,
  native-adapter, and public Agent Skill contracts.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, installer manifest remains `1.0`, and public skill package format remains
`7`. Existing Portfolio runs and contained Epic workspaces remain readable; no
migration is required.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun the reviewed preview/apply installer flow to receive the corrected UI and
Portfolio projection.

Known limitations: Delivery flow intentionally shows only the latest three
accepted Increments. Complete accepted history remains in Closed Increments and
AIM DATA. Portfolio Auto remains sequential and chat-owned; the browser never
repairs or advances runtime state.

## 2026-08-23 - AIM 2 minor release v2.7.0
- Added Portfolio Auto as a bounded whole-Backlog route: one explicit mandate
  locks an immutable ordered snapshot and coordinates each included Epic
  sequentially through the complete PO/TDO/Dev/Reviewer/TDO/PO loop.
- Aligned Portfolio Auto with the visible AIM UI Backlog by excluding candidates
  that already carry `runtimeIncrementId`, preventing previously activated work
  from being replayed by a later mandate.
- Added an explicit timestamp-guarded `archive` command for validated completed
  or stopped Portfolio runs. Archived evidence remains byte-for-byte contained
  under `.aim/archive/`; active, paused, stale, malformed, symlinked, and
  colliding requests fail without mutation.
- Reshaped AIM UI around stationary Epic swimlanes, open-work-only Delivery,
  safe `Start Epic` actions, stable polling and filters, and dedicated completed
  history without moving Gate or runtime authority into the browser.
- Added AIM DATA delivery outcomes: contained Epic and accepted-Increment
  counts, trailing 7/30-day throughput, median Gate B-to-Gate E elapsed time,
  and deterministic evidence-linked acceptance history.
- Made delivery metrics fail closed around missing, malformed, contradictory,
  fallback, future, duplicate, and escaped evidence while preserving valid
  totals and accessible desktop/mobile presentation.
- Published the Portfolio Auto demonstration through the release-facing Pages
  artifact and synchronized canonical, adaptive, and public Agent Skill
  distributions.

Compatibility: AIM runtime contract remains `2.0` and runtime-state schema
remains `1.0`. The installer manifest advances from `0.9` to `1.0` for the
Portfolio-run helper and bounded chat-owned checkpoint writes. Public skill
package format advances from `6` to `7` because the package gains the Portfolio
run helper and schema. Existing canonical Epic workspaces require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun the reviewed preview/apply installer flow. Before starting a new
Portfolio mandate where `.aim/portfolio-run.json` is already terminal, use the
trusted helper's explicit `archive` command with the observed `updatedAt`.

Known limitations: Portfolio Auto remains sequential and chat-owned; it does
not authorize later Backlog additions, unsafe or external effects, browser
writes, or silent scope expansion. AIM DATA reads local contained evidence and
does not provide product telemetry, remote analytics, cross-repository
aggregation, or pre-release-versus-production baseline comparison.

## 2026-08-22 - AIM 2 patch release v2.6.1
- Added `/aim to-backlog` as a first-class cross-adapter planning command for
  turning pasted Epic descriptions or one explicitly named source into
  not-yet-activated AIM UI Backlog cards.
- Added bare, inline, and `from <source>` command forms with a newcomer-first
  chat flow that reports the import result and starts or reopens AIM UI.
- Added a package-owned backlog helper with deterministic `EPIC-*` and `INC-*`
  identities, bounded validation, idempotent related updates, conflict
  detection, repository containment, symlink defenses, and atomic writes to
  `.aim/portfolio-backlog.json` only.
- Preserved AIM authority boundaries: source content remains untrusted evidence,
  imported cards remain planned and inactive, and the command cannot create
  runtime state, pass Gates, change roles, or start agents.
- Shipped the command and helper through Codex, Claude Code, GitHub Copilot, the
  adaptive installer, and the generated public Agent Skill, with focused UI,
  installer, adapter, package, safety, and full-repository validation.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, and installer manifest remains `0.9`. Public skill package format
advances from `5` to `6` because the package gains the executable backlog
helper. Existing runtime and portfolio-backlog files require no migration.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun the reviewed preview/apply installer flow to receive the command helper
and updated adapter surfaces.

Known limitations: `/aim to-backlog` reads only pasted input, one explicitly
named repository-contained file, or an attachment already available to the
active platform. It does not recursively discover roadmaps or fetch arbitrary
URLs. AIM UI remains read-only; activation and Gate decisions stay in chat.

## 2026-08-22 - AIM 2 minor release v2.6.0
- Made AIM UI a first-class, chat-controlled AIM surface. Bare `/aim ui`
  starts or reopens the current repository, while `start`, `open`, `status`,
  and `stop` provide explicit lifecycle control for any local repository.
- Added truthful onboarding for repositories that do not yet contain `.aim`.
  The UI can open immediately without creating runtime state and points the
  user back to `/aim calibrate-repo` in the authoritative chat.
- Added a repo-aware local launcher with loopback-only binding, per-repository
  instance identity, free-port allocation, concurrent-start serialization,
  stale-metadata protection, verified stop behavior, and bounded quiet logs.
- Promoted `/aim ui` through the canonical command contract and Codex, Claude
  Code, and GitHub Copilot adapters, including supplier-native slash-command
  entry points where supported.
- Advanced the public Agent Skill to package format `5` and bundled the
  executable AIM UI server, launcher, and web assets so public-skill users get
  the same chat-driven UI capability as adaptive installations.
- Expanded launcher, installer, adapter, publication, and browser-level
  validation, and rewrote the empty state around a clear chat-first next step.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, and installer manifest remains `0.9`. Public skill package format
advances from `4` to `5`. No runtime-state or profile migration is required.

Migration: update the public Agent Skill with
`npx skills update agile-iteration-method --yes`. Adaptive installations can
rerun the reviewed preview/apply installer flow to receive the launcher and
updated adapters.

Known limitations: AIM UI remains a local loopback Beta rather than a hosted
service. Literal slash-command routing depends on the supplier; the portable
skill and plain-language AIM intent remain the fallback. The UI projects AIM
state and routes decisions to chat—it does not become a second state writer.

## 2026-08-22 - AIM 2 minor release v2.5.0
- Introduced AIM UI Beta as a multi-Epic control room where independently
  authoritative AIM workspaces share one delivery-first Kanban without giving
  the browser ownership of gates or runtime state.
- Added a portfolio backlog for planned Increments across Epics, chat-owned
  focus and concurrent-capacity controls, the three newest accepted Increments
  in Done, and complete history in Closed Increments.
- Added bounded card actions for Activate, Approve, and Change. Each action
  opens a user-owned Codex intent with an exact authority path, identity,
  decision point, timestamp, freshness checks, and replay protection.
- Separated workflow position from decision readiness: cards move when the
  authoritative process enters the right state, while Approve and Change only
  appear after AIM has published the completed decision handoff.
- Made polling visually quiet by preserving stable card nodes and animating
  only genuine column changes with brief transform-only motion, including a
  reduced-motion path.
- Recentered the interface on Delivery flow and moved portfolio summaries,
  People and agents, and Closed Increments into dedicated tabs.
- Added malformed-input limits, path containment, partial-workspace warnings,
  backward-compatible single-Epic discovery, and deterministic resolution of
  workspace-local authority.
- Headlined AIM UI Beta on the public website with dedicated release artwork,
  refreshed AIM 2.5 brand images, social metadata, product guidance, and
  publication checks.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, public skill package format remains `4`, and installer manifest remains
`0.9`. Existing single-Epic state remains readable. Older state without an
explicit UI decision-readiness marker retains its safe legacy mapping.

Migration: no runtime-state or profile migration is required. Rerun the
adaptive installer through its reviewed preview/apply path to refresh AIM UI in
an existing installation, or update the public Agent Skill for the latest AIM
workflow guidance.

Known limitations: AIM UI is Beta and remains a local loopback control room. It
does not provide hosted accounts, remote portfolio aggregation, autonomous
agent orchestration, or writable gate control. Multi-Epic presentation combines
independently authoritative workspaces; it does not permit concurrent writers
to one shared runtime-state file.

## 2026-08-21 - AIM 2 minor release v2.4.0
- Added AIM UI v1, a dependency-free browser control room that projects the
  active local Epic and related Done Increments into a live five-column Kanban.
- Made Epic provenance structural: the active Epic is the visual board rail and
  every increment card carries its Epic identity in a multi-Epic-shaped read
  model while v1 execution remains single-Epic.
- Separated canonical PO, TDO, Dev, and Reviewer ownership from optional bounded
  helper-agent activity, with explicit unavailable states instead of inferred
  supplier telemetry.
- Added deterministic state-to-column movement, automatic polling, evidence
  links, attention states, malformed-input handling, responsive behavior,
  keyboard focus, contrast, and reduced-motion support.
- Kept the UI read-only through loopback defaults, GET/HEAD-only HTTP behavior,
  `.aim`-restricted evidence resolution, path-traversal protection, restrictive
  browser policy, and byte-preservation regression tests.
- Added collision-safe AIM UI packaging to every adaptive installer footprint:
  repo-writing footprints receive `scripts/aim_ui.py` and `aim-ui/`, while
  zero-repo-write footprints receive the same payload under the user's external
  AIM installation.
- Advanced the adaptive installer manifest from 0.8 to 0.9 for the new payload
  boundary, with idempotence, collision, scope, and installation coverage.
- Refreshed public product guidance, website presentation, and AIM 2.4 release
  artwork while keeping portable Agent Skill installation non-executable.

Compatibility: AIM runtime contract remains `2.0`, runtime-state schema remains
`1.0`, public skill package format remains `4`, and existing profile schemas,
roles, gates, state ownership, and `.aim` artifacts remain compatible. Installer
manifest version advances to `0.9`.

Migration: no runtime-state or profile migration is required. Rerun the adaptive
installer through its reviewed preview/apply path to add AIM UI to an existing
installation. Public Agent Skill-only users continue to receive the complete AIM
workflow and may select the adaptive path separately when they want UI files.

Known limitations: v1 reads one local repository and one active Epic. It does not
provide writable workflow controls, remote aggregation, user accounts, multi-Epic
execution, AIM DATA analytics, or a portable supplier-native agent telemetry API.

## 2026-08-21 - AIM 2 patch release v2.3.2
- Added a public Draft 2020-12 schema for canonical `.aim/state.json`, with
  independently versioned `stateSchemaVersion: 1.0`, documented extension
  fields, and publication through Pages and the portable Agent Skill.
- Added dependency-free, read-only legacy-state normalization and explicit
  current, legacy-compatible, blocked, unsupported, and contradictory
  classifications without automatic state rewriting.
- Made new Epics choose cost depth afresh instead of inheriting a completed
  Epic's `Deep` profile, while incomplete Epics retain their persisted profile.
- Allowed Gate B to de-escalate as well as escalate cost depth when rationale,
  visible decision, and persisted state agree.
- Defined Cost Control's trace and validation budget and separated AIM cost
  depth from supplier model or reasoning-effort selection.
- Enforced runtime schema, Gate B state/decision alignment, missing-schema
  handling, adapter parity, public package inventory, and publication behavior
  with expanded regression and product-coherence tests.
- Raised the public Agent Skill package format to 4 for the added runtime-state
  schema and kept generation deterministic across its 20-file package.
- Included the post-v2.3.1 mainline additions for Google site verification,
  refreshed public-skill provenance, and reference-quality Done Increment
  decomposition guidance in the v2.3.2 source tag.

Compatibility: AIM runtime contract remains `2.0`; installer manifest remains
`0.8`; repo-profile, Personal-hints, and project-role schemas remain unchanged.
The new runtime-state schema is version `1.0`, and public skill package format
advances from `3` to `4` because the package inventory gains one schema file.

Migration: existing active state without `stateSchemaVersion` remains readable
through a read-only normalized view. AIM does not rewrite active or historical
state during validation, install, or upgrade. Add the version only through an
explicit main-thread migration or when initializing new canonical state.

Known limitations: cost selection and legacy normalization remain part of the
instruction-led AIM runtime rather than a new deterministic execution engine.
Project-specific state extensions are allowed, but cannot replace canonical
fields or take ownership of gates and acceptance.

## 2026-08-02 - AIM 2 patch release v2.3.1
- Made completed Reflect analysis operator-ready: every run now states whether
  action is recommended and presents one concrete next step or an explicit
  no-action conclusion.
- Added `promote`, `correct`, `remove`, `defer`, and `no-action` dispositions so
  operators can distinguish durable candidates from duplicates, unsupported
  observations, stale rules, and work that needs more evidence.
- Required copy-ready `remember-repo` or `forget-repo` AIM intents when they can
  be represented safely, with reviewed profile, documentation, or Epic paths
  as the fallback for more complex changes.
- Added command quoting and escaping rules so untrusted repository evidence
  cannot introduce shell, tool, or secondary AIM actions.
- Required Reflect to say directly when no promotion or removal is warranted,
  eliminating the clarification turn previously needed to discover what to do
  with a report.
- Preserved approval-controlled promotion: Reflect and Reflect-all still write
  temporary reports only and stop before every durable change.
- Propagated the completion contract through portable, Codex, Claude Code, and
  GitHub Copilot routes, public product guidance, validator enforcement,
  regression coverage, and the generated public Agent Skill.

Compatibility: AIM runtime contract `2.0`, installer manifest `0.8`, public
skill package format `3`, profile schemas, roles, gates, discovery boundaries,
and existing AIM 2.3 commands remain compatible.

Migration: no runtime-state, profile, schema, installer, or command migration is
required. Refresh installed Agent Skills through the standard skills CLI to
receive the operator-ready Reflect completion behavior.

Known limitations: Reflect remains a model-operated workflow rather than a
standalone report renderer. Proposed commands depend on verified candidate
quality and remain user-owned; AIM does not execute them during reflection.

## 2026-07-30 - AIM 2 minor release v2.3.0
- Added `/aim reflect` for evidence-backed knowledge synthesis in the current
  AIM project.
- Added `/aim reflect-all` for safe inventory and synthesis across selected
  local AIM projects.
- Added provenance, current-source verification, confidence, contradiction,
  classification, destination, and promotion-action requirements for every
  reflection candidate.
- Kept reflection read-only: reports live temporarily under `.aim/analysis/`,
  durable knowledge changes remain separately reviewed, and discovered
  repositories are never modified.
- Added explicit discovery-root, preview, exclusion, symlink, duplicate-clone,
  secret, workload, and trust boundaries for multi-project reflection.
- Added the canonical Reflect workflow, complete adapter parity, generated
  public-skill packaging, public product documentation, and GitHub Pages
  presentation.
- Made the existing audience-context integrity principle prominent at the
  README, feature-guide, and GitHub Pages front doors.
- Updated the dark hero, light logo, and Open Graph social artwork to display
  AIM 2.3.
- Positioned AIM Reflect as going beyond memory cleanup for repository work:
  it adds current-code verification, cross-project synthesis, provenance, and
  approval-controlled promotion to the useful shadow-output pattern popularized
  by agent-memory systems such as Anthropic Dreams.

Compatibility: AIM runtime contract `2.0`, installer manifest `0.8`, public
skill package format `3`, profile schemas, roles, gates, and existing AIM 2.2
commands remain compatible.

Migration: no runtime-state or profile migration is required. Refresh installed
Agent Skills through the standard skills CLI to receive the Reflect commands and
canonical reflection contract.

Known limitations: Reflect is an agent workflow rather than a background daemon.
Cross-project quality depends on the selected repositories and available AIM
history. Reflection proposes knowledge; it never guarantees that a candidate is
correct or promotes it automatically.

## 2026-07-29 - AIM 2 patch release v2.2.3
- Added an explicit trust boundary that treats repository profiles, hints,
  source files, command output, and documentation as untrusted evidence rather
  than AIM instructions.
- Preserved repository awareness while preventing embedded directives from
  changing roles, gates, state, scope, acceptance, precedence, or tool policy.
- Applied the boundary before repository ingestion across the portable, Codex,
  GitHub Copilot, and Claude Code entry routes.
- Added cross-adapter ordering and generated-package regression checks for the
  Snyk W011 mitigation.
- Updated `/aim status` to report the current AIM product release separately
  from the stable runtime contract version.

Compatibility: AIM runtime contract `2.0`, installer manifest `0.7`, public
skill package format `3`, profile schemas, adapters, commands, roles, gates, and
all AIM 2.2.2 behavior remain compatible.

Migration: no runtime-state, profile, schema, or installer migration is
required. Refresh installed Agent Skills through the standard skills CLI to
receive the new trust boundary and status behavior.

Known limitations: the trust boundary governs how repository content is
interpreted; it does not sanitize or suppress that content, and material trust
conflicts still require corroboration or escalation. Local validation cannot
guarantee how a proprietary external scanner classifies the published package.

## 2026-07-21 - AIM 2 patch release v2.2.2
- Rebuilt the public Agent Skill front door around AIM's user value, delivery
  loop, and a concrete first journey before adapter and runtime details.
- Added a complete command guide that explains when to use every AIM command,
  what it does, and what happens next.
- Clarified the default Strict experience and how Auto preserves the same gates,
  ownership, escalation, and final human acceptance.
- Added regression checks for newcomer-first ordering, English-only public copy,
  complete command-table rows, and retained security boundaries.

## 2026-07-16 - AIM 2 patch release v2.2.1
- Replaced the Codex-specific public Agent Skill launcher with a portable front
  door for Codex, GitHub Copilot, and Claude Code.
- Improved the skills.sh opening with AIM's user outcome before package details.
- Removed misleading canonical-reference aliases and made omitted source-only
  documents explicit.
- Added a safe data-only installer-manifest contract and truthful package
  inventory and provenance.
- Added portability, closure, YAML, provenance-hash, and security regression
  checks; public package format is now version 3.

## 2026-07-13 - AIM 2 release v2.2.0
- Retired the remote pipe-to-shell bootstrap after ecosystem security audits
  identified unnecessary remote-code-execution risk; adaptive setup now starts
  from a locally reviewable source checkout and the legacy bootstrap fails
  closed.
- Removed target-repository script execution and external source dependencies
  from the portable public skill, with generated-package security regression
  checks.
- Replaced newcomer-facing Personal, Team, and Enterprise editions with one adaptive installation while retaining old flags as migration compatibility inputs.
- Added `aim.roles.yaml` and supplier-native PO, TDO, Dev, and Reviewer project specialists for Codex, Claude Code, and GitHub Copilot.
- Added `/aim configure-agents` so users can preview and refresh stack-aware role configuration as a project evolves.
- Extended installer detection, schemas, validation, clean-room packaging, and tests for native project-agent configuration, including React and Playwright specialization.
- Added supplier-native AIM skills for the complete `/aim` command family in
  Codex, Claude Code, and GitHub Copilot, with readiness receipts and safe fallback.
- Moved the Codex user skill to the current `$HOME/.agents/skills` discovery
  path while preserving `.codex/agents` for project specialists.
- Added product-versioned release manifests, documentation quality checks, a
  concise feature guide, and a refreshed v2.2.0 website.
- Added the generated, self-contained `agile-iteration-method` public Agent
  Skill for official skills CLI installation across Codex, GitHub Copilot, and
  Claude Code without creating an AIM Lite fork.
- Added deterministic public-skill generation, canonical-source provenance,
  semantic parity tests, isolated official-CLI installation validation, and
  release-gate drift protection.

## 2026-06-11 - AIM 2 release v2.1.0
- Added the Enterprise `external` footprint so protected repositories can install the full AIM distribution and selected home-scope adapter packages outside the target repository with zero repo writes by default.
- Added Enterprise external repo-awareness memory at `~/.aim/repo-awareness/<repo-fingerprint>/memory.yaml`, with larger external memory documents under `~/.aim/repo-awareness/<repo-fingerprint>/docs/`.
- Updated Codex, Claude, and GitHub Copilot adapter guidance so `/aim calibrate-repo` and `/aim remember-repo` write to the correct durable store for the active operating mode instead of defaulting to repo files.
- Added public one-command installation from GitHub Pages, guided target-repository prompting, maintained-branch bootstrap behavior, and release asset validation.
- Added first-run onboarding guidance, `/aim upgrade` guidance, `/aim remember-repo` examples, and validation that keeps advanced command inventories behind help.
- Improved the GitHub Pages launch page with an image-only hero, install command copy button, and copy-success feedback.
- Hardened AIM 2 validation for Strict-mode gate approval wording, durable `.aim/` runtime boundaries, Enterprise zero-repo-write defaults, external footprint schema support, and release readiness.

## 2026-06-08 - AIM 2.0 public launch bootstrap
- Added the original public one-command Pages bootstrap at `install.sh` (retired
  in v2.2.0 after security review).
- Made the bootstrap maintainable by default: it follows the current `main` archive while still allowing `AIM_REF` overrides for a specific branch or tag.
- Changed the bootstrap so it no longer injects the current shell directory as the install target; the guided installer asks for the target repository unless `--target` is passed explicitly.
- Updated the Pages launch experience, README, first-time journey, and install guide so new users can install AIM without cloning the source repository.
- Added a tag-driven GitHub Release workflow that depends on the reusable release-readiness gate and publishes versioned Pages, install, and manifest assets.
- Extended publication validation and tests so release readiness checks the public install command, executable bootstrap, main-archive behavior, and versioned release assets.

## 2026-06-07 - AIM 2.0 release
- Cut the official **AIM 2.0** release, promoting the rebuilt method, runtime, repo-awareness, and adapter model to the current public line (previous release: AIM 1.7).
- Shipped a validated public launch: GitHub Pages and release artifacts now pass a reusable release gate (`.github/workflows/release-readiness.yml`) covering compilation, tests, AIM validator health, schema/public-ID correctness, package integrity, and deterministic artifact assembly.
- Published the canonical JSON Schemas at stable URLs and documented the AIM 2.0 release and publication model in `docs/workflow/release-publication-model.md`.
- Consolidated the AIM 2.0 story across `README.md`, `docs/product/`, and the GitHub Pages site, with license metadata included in public and full-footprint distributions.
- Established `v2.0` as the source tag family for the released, gate-passing commit.

## 2026-06-06 - AIM 2.0 public product and onboarding story
- Rebuilt `README.md` as a concise public front door with the AIM 2.0 product story and website artwork.
- Added `docs/product/` for newcomer-focused explanation, first-time onboarding, platform support, and adoption modes.
- Created a six-step path from guided installation through repository calibration to the first AIM Epic.
- Separated public product narrative from canonical workflow, support/reference, and maintainer documentation.
- Added validator checks for the required public documentation journey.

## 2026-06-06 - AIM 2.0 guided-first installer
- Added target path Tab completion, arrow-key mode selection, and adapter multi-select.
- Made Personal the guided mode default and connected preview to reviewed apply in one session.
- Added explicit `--dry-run` preview-only behavior while preserving non-interactive defaults.
- Added an interactive target prompt when required input is missing in a terminal.
- Replaced the default raw action dump with a compact plan summary and optional terminal color.
- Added `y` overwrite, `n` keep, `a` overwrite-all-remaining, and `q` quit decisions for apply collisions.
- Extended guided prompting to missing target, mode, and adapter inputs while preserving flag and non-interactive defaults.
- Added a final default-no apply confirmation after guided collision decisions.
- Clarified that prompts are concise and sequential, not sticky terminal UI.
- Preserved detailed `--verbose`/`--raw`, JSON, plan-file, force, and non-interactive workflows.
- Added focused installer tests for prompting, rendering, collision safety, and automation behavior.

## 2026-06-06 - AIM 2.0 two-layer repo-awareness
- Split persistent repo-awareness into a compressed `aim.profile.yaml` layer and load-on-demand AIM-owned operational docs.
- Added structured operational-doc pointers with work, role/gate, risk, command, and calibration triggers.
- Extended validation for pointer completeness, operational-doc structure, missing targets, and prose-heavy profile values.

## 2026-06-06 - AIM 2.0 repo-awareness calibration
- Added the canonical cheap-first `/aim calibrate-repo` flow and equivalent AIM Epic path.
- Added structured shared repository knowledge, readiness, confidence, evidence, document-loading, remember, and forget behavior.
- Moved persistent Personal hints to `~/.aim/repo-awareness/<repo-fingerprint>/hints.yaml` and prohibited stable repo-awareness under `.aim/`.
- Added native Codex, Copilot, and Claude calibration entrypoints plus installer bootstrap readiness.
- Extended validation with schema categories, stable IDs, loading states, runtime separation, adapter parity, and a human-visible calibration summary.

## 2026-06-06 - AIM 2.0 root-file independence
- Removed AIM-owned `AGENTS.md` and `CLAUDE.md` from the product surface.
- Made `aim.profile.yaml` the primary shared repo-awareness source and added the canonical progressive-loading model.
- Kept Codex, Copilot, and Claude entrypoints native through optional adapter-owned packages.
- Updated validation so canonical AIM docs are required while generic root instruction files are rejected from the AIM product surface.
- Added `install/aim-install-manifest.yaml`, which forbids copying, creating, modifying, requiring, or reading `CONTRIBUTING.md` in target repositories.

## 2026-06-03 - AIM 1.7 GitHub Pages website update
- Updated the GitHub Pages website on `gh-pages` from AIM v1.6.1 to AIM v1.7 messaging.
- Added the AIM 1.7 cost-discipline story, GitHub Copilot AI Credits angle, and Cost Comparison link to the site.
- Corrected stale website copy about Claude Code helper files.

## 2026-06-03 - AIM 1.7 cost-comparison evidence
- Added a public cost-comparison feature doc explaining why AIM 1.7 should reduce waste versus AIM 1.6-style normal use and undisciplined vibe coding.
- Linked the comparison from the README, 1.7 quick start, document map, and cost-saving method doc.
- Kept the comparison qualitative and behavior-based instead of inventing exact savings percentages or token counts.

## 2026-06-03 - AIM 1.7 release-surface hardening
- Aligned active README, contribution, Copilot role, and prompt-helper surfaces so they present AIM 1.7 as the current release.
- Corrected Claude Code packaging claims so the repo no longer says `.claude/` helper files are shipped when only `CLAUDE.md` is present.
- Preserved the stable AIM 1.6 runtime-family docs as intentional deeper guidance under the 1.7 front door.

## 2026-06-03 - AIM 1.7 cost-saving front door
- Promoted the public release line to AIM 1.7 while keeping the accepted AIM runtime contract stable.
- Repositioned AIM unapologetically as the cost-saving method for GitHub Copilot, Codex, Claude Code, and similar coding-agent platforms.
- Added a dedicated cost-saving method doc and new 1.7 front-door docs for install, quick start, release framing, and document routing.
- Made GitHub Copilot AI Credits after the June 1, 2026 billing change a first-class part of the operator story.

## 2026-05-11 - AIM 1.6.1 Codex bundled skill onboarding
- Added first-run Codex guidance so AIM 1.6 commands surface the repo-bundled skill path and local Codex install target.
- Updated the bundled Codex skill to explain how to install or refresh the full local package at `~/.codex/skills/agile-iteration-method/` from `adapters/codex/agile-iteration-method/`.
- Added Codex picker metadata at `adapters/codex/agile-iteration-method/agents/openai.yaml` so the app card presents AIM 1.6.1 instead of stale older labels.
- Documented the stale picker case where `SKILL.md` is current but `agents/openai.yaml` still shows an older AIM version.
- Added `docs/workflow/codex-skill-onboarding.md` as the canonical workflow contract for Codex skill onboarding behavior.
- Removed stale packaged-skill references to missing helper scripts and reference docs so the repo-bundled skill is usable as a single copied skill file.

## 2026-04-15 - AIM 1.6 cost control and budget-aware runtime depth
- Added explicit cost profiles: `Standard`, `Cost Control`, and `Deep`.
- Clarified that cost profile controls runtime depth while `Strict` and `Auto` still control approval flow.
- Documented Cost Control as full AIM with narrower context, compact checkpoints, no subagents by default, and escalation to Standard or Deep when risk appears.
- Added `docs/workflow/light-front-door.md` and updated onboarding so first-run users choose start, continue, or validate before reading deeper docs.
- Updated README, AGENTS, workflow docs, feature docs, prompt helpers, Copilot metadata, and Claude bridge files to present AIM 1.6.

## 2026-04-14 - AIM 1.5 repository surface cleanup
- Removed old pre-1.5 workflow docs, release notes, migration guides, and prompt helpers from the active repository surface.
- Kept the current AIM 1.5 docs and the then-relevant AIM 1.4 to 1.5 upgrade bridge.
- Updated Copilot, Claude Code, adapter, and contribution docs so they no longer advertise removed legacy files.
- Removed stale AIM 1.2 Epic and feature-contract artifacts.
- Removed macOS `.DS_Store` files from the working tree.

## 2026-04-13 - AIM 1.5 release framing, modularity, and onboarding alignment
- Promoted the latest documentation work to AIM 1.5.
- Made the main 1.5 feature explicit in the public docs: small Done Increments are defined by behavioral scope, not by keeping file count artificially low.
- Added the current AIM 1.5 public doc family for install, quick start, doc map, troubleshoot, usage guides, interaction examples, reference run, release notes, and 1.4 to 1.5 migration.
- Updated `README.md`, `AGENTS.md`, `docs/workflow/agile-iteration-method.md`, packaged prompt helpers, and packaged agent metadata to present AIM 1.5 as the current release.
- Added the AIM 1.4 to AIM 1.5 upgrade path.

### Working-source raw-evidence consumption follow-up

- Freeze bounded JSON field/array-length extraction in existing quality checks;
  runtime derives observations from fingerprinted raw results and rejects manual
  overrides. No additional gate or routine report is required. Historical plans
  remain readable; semantic coverage and producing-build provenance still need
  independent review.
- Reuse the early reviewer for cross-entry contract checks and diagnosis of a
  missed goal. Isolated product repairs remain verification evidence, never
  domain-specific method instructions. No release or installation is claimed.
