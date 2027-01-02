<!--
GENERATED FILE. DO NOT EDIT DIRECTLY.
Generated from canonical Agile Iteration Method sources.
Regenerate with: python3 scripts/build_public_skill.py
Source: docs/workflow/model-pools.md
-->

# Model choice and shared budgets

The receiving agent remains coordinator. When the owner explicitly delegates
model choice, freeze an optional `executionPlan.modelPool` in the normal Native
delivery plan. Its Gate B approval covers subsequent child choices within that
pool and resource allowance; no extra approval is required per child. A role,
profile, model name or available host slot supplies no authority by itself.

Model and reasoning effort are an approved **pair**, not two interchangeable
lists. Discover the actual host/account capabilities first. Do not infer model
quality, availability, prices or accepted effort levels from a model name.
Historical plans without a pool keep their original inherited behavior.

## Plan and configuration

For example, after the owner approves these exact settings and boundaries:

```json
{
  "modelPool": {
    "version": 1,
    "choices": [
      {"id":"focused","model":"gpt-6-luna","reasoningEffort":"xhigh"},
      {"id":"integration","model":"gpt-6.1-sol","reasoningEffort":"medium"},
      {"id":"demanding","model":"gpt-6-astra","reasoningEffort":"medium"}
    ],
    "budget": {"maxStarts": 6}
  }
}
```

These are illustrative choices, not mandatory models or a cost ranking. The
coordinator chooses from the approved pairs according to the actual task, risk,
known remaining resources and uncertainty. Explain the choice concretely. More
reasoning on one model is not a common capability scale across models. Preserve
independent review; no model choice grants acceptance or new scope.

For representative assignments, record judgments such as these, grounded in the
approved pool and current host evidence rather than a permanent model ranking:

| Assignment | Selection reasoning to record |
| --- | --- |
| Inspect two named parsing call sites | Choose the approved focused pair when the bounded read and clear expected output fit its observed capability; spend one start and return unresolved ambiguity. |
| Implement a state transition across ledger and adapter | Choose the approved integration pair when cross-file dependencies need broader reasoning; preserve a start for separate review and account for any required cost estimate. |
| Independently challenge replay/authorization boundaries | Choose the approved demanding pair when the consequential risk and independent counterexample justify it within remaining resources; otherwise escalate the resource constraint. |

These are examples of task/risk/budget rationale, not measured comparisons of
the example models. If the approved pair is unsuitable or unavailable, stop or
choose another explicitly approved suitable pair under the remaining mandate.

`aim.roles.yaml` may contain `orchestration.modelPolicy: approved-pool` with a
`modelPool` candidate in the same format. Configuration is reusable planning
input, never approval. Copy the intended candidate into the new plan and obtain
its normal scoped decision. Later profile edits cannot alter a frozen pool.
The default remains `inherit-supplier-default`; do not silently migrate projects.

## Choose a model for the work

Users may delegate model choice or specify a single exact model and reasoning
effort for the entire assignment. With “use only my chosen model”, verify the
current session first and use a one-pair pool for any authorized children.
Keep independent review in a separate fresh session with that same pair.
If the host cannot supply it, report the mismatch. Never silently substitute,
add a second coordinator or pretend the current session changed models.

When choice is delegated, the agent supplies the smallest useful task context.
Use `aim_route.py --repo . --routing choice.json` for Direct advice or
`aim_orchestrate.py choose --input choice.json` to preview a choice. A typical
input for an approved pool follows.

```json
{
  "pool":{"version":1,"budget":{"maxStarts":3},"choices":[
    {"id":"small","model":"gpt-6-luna","reasoningEffort":"xhigh"},
    {"id":"expert","model":"gpt-6.3-astra","reasoningEffort":"xhigh"}]},
  "available":[
    {"model":"gpt-6-luna","reasoningEffort":"xhigh"},
    {"model":"gpt-6.3-astra","reasoningEffort":"xhigh"}],
  "task":{"scope":"invoice-export","role":"development","work":"bounded","risk":"normal"}
}
```

For Native use `pulse` or `schedule` with `--session "$SESSION" --delivery-id "$ID"
--slots 3 --routing assignments.json`. Keep the observed `available` pairs.
Replace `pool` and `task` with the frozen `deliveryId`, `scopeSha256` and
`activities` keyed by activity ID. Each value has scope, work and risk as above.
The graph supplies development or review and the ledger supplies the approved
pool and remaining resources. Pass the ready row's `modelSelection` to the
normal start event. Verify actual launch settings and record the observation.
A preview reserves nothing. A failure affects only that assignment.

- For an explicit exclusive choice, supply `only` and the observed `current`
  as exact pairs shaped like the available entries. The owner takes priority
  over learned preferences. An unavailable pair gets no fallback.
- For delegated choices, initial hypotheses are Luna 6 for a bounded change,
  Terra 6.1 for visual inspection, Sol 6.2 for integration and Astra 6.3 for
  complex work. Classify by evidence needed. Comparing a screenshot may be
  visual. Creating a coherent animated character or designing a large connected
  world can require complex work. Set `risk` to `high` or `unresolved` to true for
  a consequential uncertainty that needs deeper investigation. A large file
  count alone does not establish difficulty.
- Optional `preferences` maps each work class to an approved choice ID.
  Use this for other hosts, newer models or multiple efforts on the same
  model. Supply `estimates` by choice ID in the approved cost unit for
  priced starts. No choice grants a new budget, approval or delegation.
- For a frozen comparison, record the source digest, date, role, work class,
  scope, shared checks and unit. For each independent trial record the
  observed pair, report digest, confirmed and partial checks, adjudicated
  false positives, elapsed seconds and cost (null if unknown). Use
  `aim_orchestrate.py compare --input block.json`. A demonstrated check is
  worth two points and a specific partial finding one. Independent adjudication
  supplies the labels. Keep raw probes and reports private.
- `comparisons` can supply the local history in place of the shipped examples.
  Retain unsuccessful trials. Use the same controls, model settings, quality
  bar and cost basis within each frozen block. Compare only matching scopes,
  roles and work classes from the past 90 days. A miss surfaces
  `unresolvedChecks` for an explicit counterexample and can route a challenge
  to an approved expert. It confers no demonstrated win on that expert.
  A learned preference takes three or more fully paired distinct controls,
  full demonstrated coverage and no false positives. Among equally complete
  choices a price winner must cost strictly less in every block. Unknown costs
  cannot win a price comparison. A review observation never ranks a developer.

For example, a simulation review coupling contact and motion uses scope
`realtime-contact-motion`, role `review` and work `integration`. In the bundled
comparison, all three reviewers missed the case where contact changes a
different surface. Include the returned `counterexamples` in the assignment.
Challenge the adjacent part and the intended part separately, then check
which one actually changed. A model change does not discharge this check.
Keep a blind evaluation free of hints until the original verdict is frozen.
A shared counterexample can transfer to a new pair without assigning it
another pair’s quality score. Model history expires. Keep verified product
regressions in the project's own tests.

## Choose the coordinator

When the user delegates the choice, run `choose` or use `aim_route.py --routing`
**before activation**. Use the same choice format, with the task below, and
the host's allowed model and effort pairs. Supply `current` when already in
a session. Use `only` to honor an exact user choice across roles.

```json
{"role":"coordination","scope":"delivery-coordination","work":"integration","risk":"normal"}
```

The result has a `pair` and a `coordinatorAction`. Apply `select_before_start`
at the host's supported entry point. For `keep_current`, continue in this
session. For `handoff_required`, use the existing authorized handoff path
only if available and within the user's mandate. Otherwise report the
limitation. A suggestion cannot launch a parent or child, rebind ownership,
or spend a child start. Do not open a supervisor to follow another supervisor.
Coordinator observations have their own comparison history. Include their
cost in the total even when no developers have started.

## Share one credit budget

For a shared spending limit, supply the complete usage snapshot below to
`aim_orchestrate.py usage`. Generate it from the host's available observations.
Keep this private. The user only needs to state their limit and preferences.
The numbers are illustrative, including the review and closeout estimates.

```json
{
  "unit":"credits", "asOf":"example tariff", "rates":{"example":[1,1,1]},
  "budgets":{"total":100},
  "allocation":{"reviewReserve":30,"buffer":5,"outstanding":{}},
  "samples":[{"role":"coordination","session":"lead","turn":"one","model":"example",
              "inputTokens":20000000,"cachedInputTokens":0,"outputTokens":0}]
}
```

With 20 already spent, another 45 can go to preparation or development.
A reviewer could instead use up to 75. These limits overlap. Never add
them together. The final 5 cover reporting or delayed counters. Set
`reviewReserve` to the required total for independent checks, including
previous review spend. Increase the estimate within the approved total
if rework needs another review. Always respect tighter owner limits.

1. Refresh all counters and unsettled work on a worker result, a changed
   estimate or a real budget event. Use the higher of priced counters and
   reported cost per turn. Include every active job's remaining commitment,
   for example `"outstanding":{"dev-1":{"role":"development","remaining":12}}`.
   Decrease remaining commitments as counters arrive. Release unused amounts
   on completion. Preserve cumulative usage and count each token once.
2. Use `choose --input choice.json --usage meter.json` for a priced preview,
   including the coordinator. Pass `estimates` by choice ID. With a routed
   pool, pass the same `--usage` to `pulse` and the normal `event` start.
   Each new start needs an estimate in the same unit. Pulse accounts for
   earlier proposals in the wave. The start checks again under the ledger
   lock. After starting, update outstanding work and recompute. Other hosts
   must apply the returned limits themselves.
3. At `continue`, use the shared balance for useful work. A previous estimate
   alone is no reason to interrupt a writer. At `protect_review`, preserve
   the remaining balance for independent checks and closeout. At `pause`,
   launch no additional paid work. At `reconcile`, recover missing counters,
   prices or active commitments before relying on headroom. Keep responding
   to results and preserving unfinished work. A prior approval-bound pool
   reservation remains binding even when measured usage is lower.

This is a local calculation over declared usage. It cannot terminate a
remote session or guarantee a provider bill. Keep enforcement and margin
on the host. Without `allocation`, usage stays advisory and previous
workflows remain compatible.

## Choose and launch a child

Supply `modelSelection` on the existing `activity` start request:

```json
{"choiceId":"focused","task":"Inspect the two named parsing call sites","risk":"Read-only, bounded input mapping; report uncertainty before proposing changes","budgetReason":"One of the remaining approved child starts; monetary usage is unknown"}
```

Normal `dispatch-check` and the exact CAS `activity` start enforce the same
approved pair, rationale, dependencies, capacity and cumulative allowances. The
prospective/stored receipt contains the derived `requested` pair and
`spawnRequest`. For the native Codex collaboration adapter, pass that request's
actual `model`, `reasoning_effort` and `fork_turns: none` to `spawn_agent`, with
the bounded assignment and real host task identity. Omitting those fields can
inherit defaults and does not implement the selected choice. Full context forks
cannot be combined with per-child overrides on this adapter; pass the needed
assignment explicitly. Respect custom-agent pins and verify reported settings.

Preflight is not a launch or reservation. Record the exact actual work start
under the same CAS before dispatch, bind the returned host identity and reconcile
unknown launch outcomes before retrying. Where a host returns an identity only
after session initialization, initialize without product work, account its
setup/unknown usage, then bind and check the actual work start before assigning
product work. A work-start allowance does not police arbitrary host calls or
initialization billing. Never report a fabricated identity or gate.

Coordinator/self work keeps its existing model and cannot claim a child choice.
The pool cannot grant forbidden delegation. Unsupported settings must reject,
or lead to a new checked choice of an explicitly approved alternative within the
remaining allowance; never silently substitute or create another coordinator.
The current bound-thread Codex UI bridge cannot launch children or apply their
settings and explicitly rejects pooled work before queuing. Use the supported
native collaboration path; do not switch the parent's model as a workaround.

## Resource accounting

`maxStarts` counts all retained selected-child work attempts, including running,
failed, retried, reworked and reviewer attempts. Rework, replacement sessions and
lower observed costs do not refund starts or reservations. A new delivery needs
its own actual approval and cannot silently renew a project-wide resource cap.
Root, setup and other actual usage still belong to the existing cumulative user
resource mandate; the pool is not an unlimited allowance for untracked work.

An optional `budget.costLimit: {"unit":"credits","amount":10}` is an explicit
estimate/reservation allowance, not a provider billing guarantee or a price feed.
It requires `modelSelection.estimatedCost` in that same unit on each child start.
Use owner/host-supported estimates and disclose their provenance; no catalog is
invented. Without a priced allowance, actual cost remains unknown where telemetry
is missing, rather than free. Arithmetic preserves finite JSON numeric values
exactly without rounding away a boundary reservation.

New starts account for at least each original estimate and the maximum known
reported cost for that attempt. A known overrun blocks later starts while older
valid starts remain historical. Parallel work can reveal an overrun after other
valid starts; retain and report it without rewriting their dependency hashes.
Different cost units are not silently converted. Follow the actual resource
owner/escalation path when the remaining mandate cannot support the work.

## Extend an exhausted start allowance in the same delivery

Use the trusted `aim_stories.py model-budget-context` with the active delivery,
actual coordinator, positive `additionalStarts` and a bounded `reason`:

```json
{"deliveryId":"DI-EXAMPLE","coordinatorSession":"actual-coordinator","additionalStarts":2,"reason":"Complete the reviewed in-scope correction and independent review."}
```

The read-only preview returns current CAS, decision scope and exact
`decisionEvidence`. Route it to the actual delegated resource owner. Preserve
that owner's actual answer as the returned JSON only when it faithfully records
the answer. Apply `model-budget` with the same request and ordinary `authority`
reference to that answer, using the preview's CAS. An agent authority uses its
exact `id`/`session`, frozen `orchestrate` delegation and remaining cumulative
`maxAdditionalAttempts`. A human answer can use `ownerKind: "user"` in both
preview and mutation. A template, upstream label or original mandate is not an
actual answer. Host identity and real mandate still require corroboration.

The operation appends `modelPoolExtensions`; original pool, pool hash, scope,
model choices, receipts and approvals stay historical. New selections bind their
budget revision; old selections validate against their original allowance.
An extension supplies start slots only. Original cost caps, unknown costs and
maximum known reservations continue to constrain every start.

When a Native campaign also needs resources, first record its actual bounded
owner answer through the existing `orchestrate/decide` contract. To use that same
grant for the pool, include `resourceGrant: {"outcomeId":"INT-EXAMPLE",
"decisionSha256":"<digest of the exact stored decision>"}` in the pool preview.
Obtain the actual explicit pool answer. This shares the finite grant rather than
debiting the same mandate twice. The helper subtracts activity starts since the
original grant and rejects repeated links, other owners/mandates or superseded
grants. Older unanchored grants are reusable only when unchanged campaign context
and all-node outcome coverage establish that none of their starts was spent.
Otherwise retain the grant and obtain a separately authorized allowance.

Every activity start after a pool extension, including coordinator and reviewer
starts, consumes a slot of that extension. This prevents a combined grant from
funding both extra coordinator work and the same number of extra children.
Spend the current extension before requesting another; overlapping extensions
are rejected. Standalone pool grants count alongside campaign grants across the
same mandate and all retained deliveries. Rework and recovery preserve them.
This operation supplies neither product acceptance nor a new monetary mandate.

## A new requested outcome has its own plan frame

An in-scope correction retains the original pool and campaign. A genuinely new
user outcome follows the [new-request route](user-stories.md#new-user-requests-and-their-resource-frame):
new ready Stories/Intent, normal plan with its own finite pool and work-attempt
allowance, and actual scoped approval/activation. Preserve old spending and
unfinished requirements. No concurrency, resource renewal or human replacement
decision is implied by the new request alone. Unknown monetary use stays unknown;
outer mandate limits still bind. Use the existing plan evidence to explain the
new frame; a pool budget is not all host usage or an implementation-only counter.

## Observe the actual result honestly

Attach a hash-bound `modelObservation` JSON reference to a running observation
update or terminal activity request. The artifact contains:

```json
{"modelObservationVersion":1,"deliveryId":"DI-EXAMPLE","scopeSha256":"<approved scope>","activityId":"implement","session":"<actual child>","attempt":1,"source":"host","dispatchAccepted":true,"model":"gpt-6-luna","reasoningEffort":"xhigh","actualCost":null}
```

Sources are `host`, `worker` or `unknown`. Missing settings/cost use `null`;
dispatch acceptance is separately true, false or unknown. A successful host
request, worker self-report or copied requested pair is not host-confirmed
configuration. Evidence binds every reported field to the exact scope, child
and attempt; source labels remain declarations, not authenticated host identity.
Projection retains requested and observed settings separately.

For an existing running child, use `status: running`, its exact `session` and
`attempt`, the current `coordinatorSession` and the observation reference. This
updates evidence without starting work again, consuming another model start or
incrementing the Native campaign. Earlier running observations remain in bounded
history. Unknown/lower reports cannot erase known spend or a reported mismatch.
A known mismatch or rejected dispatch cannot become successful completion;
preserve it on the failed attempt before another checked choice.

Completed receipts remain immutable. This route does not ingest later invoices
by rewriting completed receipts. Report late unknown/actual usage through the
existing resource/owner mechanisms rather than claiming continuous billing
enforcement. Native test probes may verify explicit launch requests and returned
responses even when the host exposes no actual model/effort/cost telemetry;
those unavailable observations must stay unknown.

Model choices and retained observations/extensions have no fixed item quota.
An approved start allowance and its genuinely authorized extensions can exceed
old encoding ceilings; the exact granted amounts, cumulative owner mandate and
monetary limits still bind. Storage growth grants no resource authority.

## Compare usage by role

Count planning and technical escalations in coordination, all writer
attempts in development and independent assessment in review. Use the least
costly authorized model with demonstrated capability for each assignment.
Preserve enough capacity for independent review. For a costly coordination
signal, reduce duplicate work and large context first. Use a smaller coordinating
session only through an authorized handoff. Do not stack coordinators.

When a separate parent prepares the handoff, label those turns `handoff`.
Each turn belongs to a single role. Keep a handoff within a coordinator's
own turn under coordination. The optional `team` budget covers coordination,
development and review. The existing `total` includes all supplied turns,
including the parent. Show both amounts, mark missing observations, and
never count a missing parent as free. When `handoff_exceeds_coordination_and_development`
appears, move preparation into the fresh context and transfer only the
request reference and necessary host limits.

For a delivery, add `--repo . --delivery-id "$ID"` to `usage` or use the
coordinator's scoped pulse. AIM checks the verified request thread, active
coordinator and recorded workers for absent counters. For finer coverage add
`run` with `receivingSession`, `coordinatorSession` and a `turns` list of
the expected role, session and turn triples, including preparation, retries,
review and final reporting. Supply any zero explicitly. A missing stream
leaves the affected total unknown with a separate `knownEstimate`.
`declared_turns` means the supplied roster is covered. A host may still
omit a turn or report late. Never present the team estimate as the whole run.

With telemetry, supply a private JSON file to
`aim_orchestrate.py usage --input usage.json` or add `--usage usage.json`
to `pulse`. Example with illustrative per-million rates and an optional alert
budget in the same unit

```json
{
  "unit":"credits","asOf":"example tariff",
  "rates":{"example-model":[4,1,10]},
  "budgets":{"coordination":15,"total":100},
  "samples":[{"role":"coordination","session":"lead","turn":"setup",
              "model":"example-model","inputTokens":10000,
              "cachedInputTokens":8000,"outputTokens":400}]
}
```

Supply current prices for uncached input, cached input and output in that
order. Use an empty rates object if unknown. Input includes cached tokens.
Output includes reasoning once. Counters are cumulative within each unique
session and turn. Include retries and setup. Keep a stable role and model
per stream. Use a distinct segment for a counter reset or model change.
Supply optional cumulative `reportedCost` only from actual reporting.
Repeated snapshots replace older ones. The report compares complete reported
amounts first, otherwise like-for-like estimates. Budget signals begin at 80%.
Signals are advisory. Existing owner, host and model-pool limits still apply.

For an authorized local Codex JSONL export, repeat
`--codex-turn ROLE SESSION TURN FILE` for each selected turn. Use a complete
session export including the preceding counter baseline. The reader scopes
token deltas to that turn. Never discover or send unrelated logs. Hosts without
these records can supply equivalent scoped samples. Avoid polling and keep raw
exports out of the repository. A missing observation stays unknown. When
coverage says `missing_counters`, the amounts cover measured turns only.
Never combine estimates and reported costs for the same tokens. Never add
child reservations or overlapping campaign totals to usage or treat estimates
as verified billing. Other tools and image generation need separate evidence.

## Run independent assignments under one Story

The coordinator inspects work and resources. The owner describes the
result. Keep existing planned deliveries in their approved Native scheduler.
For one Story in progress outside a delivery, run `aim_route.py --repo .
--plan-input inspected.json` before editing. Use the normal outcomes,
coordinator, policy and Story boundaries. Match the open Epic's Intent.
Add `parts` to that Story when its outputs can be checked separately.
Each part uses the same path, read, dependency and verification fields
as a Story. Supply the actual exclusive resources for every part.

For example, a fare calculator and ticket renderer can be tested separately.
The Story owns both files and its verification checks the combined result.
These are the fields to include on that Story.

```json
{
  "paths":["price.py","ticket.py"],
  "verification":["Reopen the saved fare"],
  "parts":[
    {"id":"price","paths":["price.py"],"resources":[],"verification":["Round price"]},
    {"id":"ticket","paths":["ticket.py"],"resources":[],"verification":["Reopen ticket"]}
  ]
}
```

The coordinator supplies the already authorized `modelPool` and live
`capacity` alongside `stories`. For example, a host that actually has two
free slots, isolated workers and independent review can report
`{"slots":2,"isolatedWorkers":true,"independentReview":true,"workerReserve":2,"reviewReserve":1}`.
Use observed estimates in the pool's unit. Include the routed `choiceId`
if multiple model pairs are available. Use only the remaining allowance
after shared commitments and coordination. Never copy example permissions
or costs into a real assignment.

Follow `execution.mode` from the read-only route.

- `current` keeps one writer for coupled work, linked behavior cases,
  shared resources or insufficient capacity. Keep required checks and
  permissions. `wait` holds conflicting work. `native` resumes an existing plan.
- `queue` means the independent work and its checks fit. Run
  `aim_orchestrate.py activate --repo . --input inspected.json --expected-sha256 DIGEST`
  with the same inspected facts and returned `execution.storeSha256`.
  Confirm the returned mode. Activation creates the assignments without
  dispatching workers. Use [Drive and resume](#drive-and-resume) below.
  Retries retain the approved model and share the start and cost limits.
- `resume` or a matching entry in `assignmentStories` means read `tasks`
  status and reconcile running attempts first. Recheck current permissions,
  capacity and budget before each claim. Never start a second queue.

The explicit assignment tree below remains available to adapters with
their own approved model-specific breakdown.
Each scheduler checks the other’s active file claims before dispatch.
Use regular files for inputs, outputs and proof. Avoid symbolic and hard
links to prevent two names from hiding a shared file. Shared services,
build tools and other non-file resources still need host coordination.

Try the queue without a backlog or a model account. This uses a temporary
directory and synthetic worker and reviewer callbacks. It cannot spend credits.

```sh
echo '{"action":"simulate","size":4,"faults":true}' | python3 AIM_DIR/scripts/aim_orchestrate.py tasks
echo '{"action":"simulate","size":96,"faults":true}' | python3 AIM_DIR/scripts/aim_orchestrate.py tasks
```

Four tasks exercise two independent starters, a dependent change and a final
consumer. Sizes 1, 6, 24 and 96 partition the same 96 sample checks. For sizes
above one, `faults` injects a confirmed early exit, a bad value and a record
delimiter error that only breaks the combined file. Check `verifiedChecks`,
`integrated`, `starts`, `peak`, `retries` and `escalations`. Simulated units and
elapsed time say nothing about model performance. Never feed these results
to a model calibration or claim owner acceptance from them.

### Prepare the assignment tree

Use `python3 AIM_DIR/scripts/aim_orchestrate.py tasks --repo . --input request.json`.
Preview first with a request such as the following.

```json
{
  "action": "preview",
  "plan": {
    "id":"US-FARE","storyId":"US-FARE","maxWorkers":2,
    "modelPool":{"version":1,"budget":{"maxStarts":6,"costLimit":{"unit":"credits","amount":20}},
      "choices":[{"id":"focused","model":"gpt-6-luna","reasoningEffort":"high"},
                 {"id":"integration","model":"gpt-6.2-sol","reasoningEffort":"high"}]},
    "profiles":{"focused":{"depth":1,"reserve":1},"integration":{"depth":0,"reserve":3}},
    "route":["focused","focused","integration"],"reviewReserve":1,
    "tree":{"id":"fare","goal":"Display the saved ticket total","children":[
      {"id":"price","goal":"Calculate the fare","writes":["price.py"],"checks":["Round to cents"]},
      {"id":"receipt","goal":"Print the saved fare","writes":["receipt.py"],"reads":["price.py"],
       "dependsOn":["price"],"checks":["Reopen the original total after a restart"]}
    ]},
    "integrationCheck":"Quote, save and reopen a discounted ticket from a fresh process."
  }
}
```

The first choice selects a depth in the declared tree, starting at zero.
The planner keeps every leaf goal and check and merges dependencies within
a group. Later choices retry that same scope in fresh sessions. Specify the
route, estimates and model/effort pairs from actual authority and observations.
Depth and branching are project inputs. There is no universal model ratio.
Give shared code a single writer. Use literal relative file paths. A read of
another output implies a prerequisite. Declare additional edges by leaf ID.
An investigation can write a report. Supply the real integration check separately.

### Drive and resume

For a new local Story, move the card to In Progress and use its ID for both
IDs. Change the request action to `create` and add the same `id` beside
`action`. The queue uses `.aim/assignments/<id>.json`. A scratch repository
without a backlog can also host isolated exercises. Once created, send the
queue ID with every action. For example, `{"action":"status","id":"US-FARE"}`.

- The trusted host calls `aim_quality.task_queue.drive(repo, queue_id,
  slots=capacity, worker=worker, review=review)` to refill slots as results
  arrive. Supply the total capacity authorized for this queue. The driver
  subtracts running reservations, including those from a previous process.
  The worker callback receives one assignment and returns a submit or stop event. The separate review
  callback receives a pending item or the final integration check and
  returns a verification or correction event. Callbacks omit id and ticket.
  The driver binds these to the active request. Only the host can launch
  agents. Check actual permissions, model and effort, budget, workspace
  isolation, write scope and session identity at every dispatch. Do not
  execute code or load callbacks supplied in a plan or agent output.
- For the CLI, pass only currently free slots to `claim`. Run each returned
  assignment in a fresh session. Each reservation holds a slot until the host
  reports its outcome. A worker gets the scoped goal, checks, input hashes,
  writable paths, approved choice, prior feedback and ticket. Supply the
  actual source files through the host's isolation mechanism.
- After checking the returned files in the target, send `submit` with
  `ticket`, actual `session`, observed `choice` including its ID, model and
  reasoning effort, and numeric `cost`. This requests verification. A
  confirmed exit without a candidate takes `stop` with ticket, session,
  cost and `reason`. Add `blocked:true` to hold it until `unblock` with
  `task` and the blocked attempt’s `ticket`. A lost connection leaves the
  reservation running. Reconcile the original ticket before retrying.
  A model mismatch consumes the attempt.
- Run independent checks against the exact snapshot. Each successful
  assessment supplies a unique repo-relative JSON `proof` file with
  `ticket`, `snapshot`, independent `reviewer` and `checks`. For each
  required ID provide `{"passed":true,"observation":"Saved and reopened 1250 cents"}`
  using the real measured observation. Send `verify` with ticket, proof path
  and review cost, or `reject` with ticket, reason and cost. For the
  final `integration` use `integrate` with the same proof format, or
  `rework` with ticket, affected task, reason and cost. Retain proof files.
  The host attests observations. AIM checks completeness, identities and
  matching file contents but cannot authenticate the person or the test.
- Use `status` after interruptions and `history` for tickets, costs and
  checks. Start the driver again to process pending assessments and ready
  work. If the reviewer disconnects, the driver collects remaining worker
  results and leaves the assessment pending. If files change during review,
  the driver records the assessment cost and discards its verdict.
  Previously verified tasks keep their status while their inputs,
  outputs, proof and prerequisites remain current. An exhausted route
  reports `escalate` and waits for a decision. A changed model allowance
  requires a separate approved plan. Never reset spend by starting over.
  Record setup and coordination through `overhead` with a stable `eventId`
  and `cost`. The driver pauses new work and checks on `budgetHold` when
  spend plus reserves exceeds the limit. Reserves cannot cap provider
  billing. The host must enforce the real shared budget across queues.
- Pausing the card holds new assignments. Review and finish check current
  integration on a linked card. Product review, proof and owner decisions
  still follow the normal Story workflow. A queue never accepts a Story.

## Compare checkpoints for one writer

Keep Stories tied to user outcomes. A checkpoint is a place for the same
writer to test a group of behaviors. It costs no new agent start by itself.
AIM uses a provisional starting policy for the exact developer model
`gpt-6-luna`. Give the same writer one small local step per separable
behavior group. A single group stays intact. Choose cases by observable
outcome and put tightly coupled ones in `together`. Keep shared state under
one author. Recheck combined behavior independently. The policy is a
hypothesis about focus. Improved model quality still needs a paired trial.

A selected Native writer receives `workPackages` at dispatch, start and
resumption. Include the sequence in the worker prompt. Work through it
locally without new starts, approvals, review rounds or coordinator messages
per step. Recheck affected cases after changes. Use one final handoff with
current evidence. A known launch mismatch suppresses the layout. When no
cases are listed, multiple existing acceptance criteria can guide the same
writer without changing the frozen proof requirements.

In Direct, include the known `model` and `reasoningEffort` with the cases
in `coverage`, or use `--model` and `--reasoning-effort` with a single
inspected assignment in `aim_route.py`. A simple task needs no extra call.
Model hints never grant permission to start a worker or change the model.

For example, save the following as a private `sizing.json` for an experiment.
Use actual available model settings and fixed controls for real comparisons.

```json
{
  "model":"gpt-6-luna", "reasoningEffort":"high", "role":"development",
  "task":"replay fixture v1 at the same starting revision",
  "controls":"same instructions, independent reviewer and rubric v1",
  "resources":"one writer, 15 minutes, identical host and budget",
  "unit":"credits", "asOf":"example tariff v1", "costBasis":"estimated",
  "behaviorCases":["save","edit","replay","reload"],
  "together":[["edit","replay"]], "checkpointCounts":[1,3],
  "integrationCheck":"Edit the level while replay is open. Verify the replay uses the saved revision."
}
```

```sh
python3 AIM_DIR/scripts/aim_orchestrate.py sizing --input sizing.json
python3 AIM_DIR/scripts/aim_route.py --repo . --sizing-input sizing.json
```

The comparison remains advisory in `sizingAdvice`. Direct also produces
the local steps for the named writer. To apply an actual comparison in
Native, attach the comparison input as `sizing` on its Story alongside
matching case order and links. A matching single Story can also take it
from `--sizing-input` with `--plan-input`. AIM freezes the resulting
profile digest, outcome, integration check and proposed count in the plan.
It leaves unrelated assignments and the number of workers unchanged.

Matched independent results for the same model and effort can replace the
starting policy, including a return to one step. A partial history cannot
establish a winner. A failed default layout calls for reassessment. A model
name match alone never transfers results to a different effort. Keep the
same task, controls and resources when supplying evidence. The host provides
that context. AIM does not infer equivalence between projects, store raw
trial logs in the plan or launch experiments automatically.

- Supply ordered `behaviorCases` or the same `behaviorAxes` used by coverage.
  Cases linked in `together` remain in one step, including all intervening
  cases. Order related cases next to each other. Every layout covers every
  case once. The shared integration check is additional. By default compare
  one and two steps when feasible. A single group stays together.
- Freeze the returned `profile` before trials. It binds the model, reasoning,
  role, task, controls, resources, cost basis, case groups and layouts. Check
  the observed settings and independent review against the experiment.
  Keep all attempts. For an interrupted run or unverified settings use
  `interrupted` or `unobserved` under its original profile. Never relabel
  unmatched historical results. Profiles and observations are declarations,
  without host authentication.
- Repeat each variant once per block in randomized order on fresh copies,
  keeping all other variables fixed. Compare another model in a separate
  profile. Add a local `trials` array to the same input and rerun. One
  illustrative entry follows. Replace the placeholder with the returned digest.

```json
{"id":"run-01","profile":"<profile>","block":"1","checkpoints":3,
 "outcome":"pass","rework":1,
 "cost":{"coordination":"2.5","development":"1.25","review":"1"}}
```

Use the independent integrated result (`pass`, `fail`, `critical`, `interrupted`
or `unobserved`). Count correction rounds in `rework`. Copy complete role
totals from `usage` for that run, with its `unit` and `asOf`. Choose either
`estimated` or `reported` (the `reportedCost` field). Use null for an unknown
role or full cost, including missing counters. A zero requires a known zero.
Cost per success includes unsuccessful attempts and is an exact ratio such
as `7/2`. When coordination exceeds development, first reduce duplicate context
and handoffs. Check for missing trials and excluded profiles.

At least three complete paired blocks are required for descriptive advice.
An interruption or missing assessment prevents a suggestion. A sole variant
with all passes wins on quality alone, even if cost is unknown. Among several
all-pass variants a cheaper choice must cost strictly less with no more rework
in every block against every other all-pass option. Ties, missing comparable
costs or conflicting rankings give no cost preference. This rule supplies
a local starting point, without statistical or cross-project guarantees.
Keep trial data private. AIM reads only the supplied input and never saves
a preference, switches models, allocates starts or edits a frozen plan here.
