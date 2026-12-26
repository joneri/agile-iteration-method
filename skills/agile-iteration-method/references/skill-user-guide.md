<!--
GENERATED FILE. DO NOT EDIT DIRECTLY.
Generated from canonical Agile Iteration Method sources.
Regenerate with: python3 scripts/build_public_skill.py
Source: docs/workflow/skill-user-guide.md
-->

# AIM user guide

Read for installation, onboarding or the full command overview.

## Choose who does the work

Try “Keep my current model and reasoning level for every role, including
a separate reviewer.” Or say “Choose from the models I approved. Include
coordination, retries and review in 100 credits. Keep 30 for review and
5 for the final report. Tell me if usage is unavailable.” The host must
support the settings and spending controls. [How the budget works](model-pools.md#share-one-credit-budget).

## Why AIM

Describe the outcome and the decisions you want to keep. AIM checks existing
commitments and chooses how to deliver the change. “Let me try each piece and
decide what comes next” requests feedback between deliveries. Asking to see
a preview or correct a defect leaves the current agreement in place.

One author can use [Direct delivery](direct-delivery.md). Recorded decisions,
a board or shared ownership use Native. Either can find [relevant checks](engineering-delivery.md#choose-checks-for-the-current-risk)
from project tests, available skills and local lessons. For example, after a
save, check the stored value and then act in the still-open view. A reload
could hide a stale selection.

## Check current activity and recover an interrupted session

Approval and rework update the delivery phase. The Board shows each
Story separately. Only an explicit start or live confirmation puts it in progress. A running receipt reserves capacity and ownership.
The Board, Graph, CLI and scheduler distinguish this registration from a recent
confirmation. Source or proof staleness is a separate condition.

Run these read-only checks from the project root with the trusted AIM directory.
Use the same commands on Codex, Claude Code and GitHub Copilot.

```sh
python3 "$AIM_DIR/scripts/aim_stories.py" --repo . activity-status
python3 "$AIM_DIR/scripts/aim_stories.py" --repo . activity-status --delivery-id DI-ORDER
```

The report includes the ledger digest, Story states, reasons, next actions and
a diagnostic row per outstanding attempt. The same Native report appears in
`status` and `/api/board` under `storyBoard.activityReport`. The activity bar
counts project-wide confirmations. Expand reservations to compare actual sessions,
times and attempts. An activity counts once regardless of its Story links.
Story and delivery totals count distinct IDs. Filters include overlapping
attempts. A blocked Story remains blocked even while a writer still holds a
claim. Imported observations and legacy helper snapshots cannot confirm work.

For each real start, record a separate heartbeat when the worker confirms
execution. With continuing direct evidence renew before five minutes elapse,
including during long operations. Use the six fields from the diagnostic
`stopPreview.target` or current assignment and a fresh operation ID. For example,
the additional heartbeat fields in an event are

```json
{"event":"heartbeat","operationId":"order-check-2","data":{"source":"worker","observedAt":"<UTC observation time including offset>"}}
```

Send the complete event through the existing coordinator, using the store digest
from the preview. For pre-orchestration plans use the returned null
`coordinatorSession` and omit `--session`. Only heartbeat and confirmed stop
are available through that compatibility path.

```sh
python3 "$AIM_DIR/scripts/aim_orchestrate.py" event --repo . --session "$COORDINATOR" --expected-sha256 "$STORE" --input event.json
```

Never renew from a timer, a poll, PID existence, tool launch, receipt timestamp
or a previous conversation. A host can report a live assignment directly and
supply a stable, host-qualified `agentId`. Only distinct attested identifiers
count as agents. Missing identities leave that count unknown. AIM relies on the
caller's attributed observations and cannot authenticate arbitrary hosts.
There is no resident monitor. Missing signals show as unknown, then stale
after five minutes. Expiry changes the display and never releases a claim,
ends an attempt, resets progress limits or changes an owner decision.

After interruption, compare delivery, scope, activity, session and attempt
against the host. Inspect the listed paths and preserve partial output.
If the same assignment is alive, resume monitoring it. If uncertain, keep
the reservation and investigate or continue independent work. When the host
confirms termination and no surviving writer, use the previewed target and
the [stopped event](native-orchestration.md#coordinate-on-events) with
the actual terminal state, `source: "host"`, `writerStopped: true` and reason. Recheck the preview on a
digest conflict. Identical operation retries cannot terminate a later attempt.
The failed receipt, host outcome and journal retain the event. Terminated
and cancelled sessions display as interrupted. Recheck the graph before
starting a new session. Existing ownership, rework, review and resource rules
still apply. No migration or blanket cleanup is required.

## Shared learning during delivery

AIM can recall one specific check for a new risk on either delivery path.
An unresolved issue may warrant a wider search. Verify advice against the
current project. Old observations can still be useful. New ones can be wrong.
Only share a generalized, evidence-backed lesson within the project's mandate.
Coverage depends on what the agent actually checked and recorded.

Ask “What did we miss here?” or use `/aim reflect` for a read-only look at
recent findings, rework and lessons from this project. Add a symptom to narrow
the search. For example, “Why did the sleeve hit the kettle when the hand
tests passed?” AIM can surface a matching finding during normal work even if
you never ask. See [project reflection](reflection.md) for coverage limits.

Profiles, architecture facts and useful successful patterns remain in their maintained
project sources. Ask for a targeted audit when a concrete stale fact,
contradiction or suspected missing lesson cannot be settled by the registry.
Its source scope and stopping point stay bounded by the actual mandate.

## Choose Ship or Loop

**Ship is the default managed delivery style.** Ask AIM for the complete agreed product result; it
implements, reviews and verifies before final owner acceptance. Choose **Loop**
when you want useful Done Increments and recurring feedback to shape the next
step. Strict/Auto controls gate decisions independently of delivery style.

Want two different Stories at once? Say “Keep working on reminders and start
CSV export too. I want to try each separately.” You can pause one, review the
other and approve them in either order. AIM coordinates changes to shared files.
For a single result, ask as usual.

Use **Graph engineering** to put your agent in charge of coordinating the work:
name the product owner, delivery responsibilities, dependencies and evidence.
The receiving agent keeps coordination unless you explicitly authorize a separate
coordinator; after handoff it becomes a relay, preserving only scoped retained
owner decisions. For example: "Use AIM in Strict Loop. Act as my product owner,
retain coordination here and delegate bounded implementation and independent review;
assess each verified increment and give feedback before selecting the next.
Your mandate covers [outcome and allowed decisions] within [resource limit]."
An agent needs that explicit human mandate for owner decisions; it uses actual
identity and scope-bound decision evidence. A separate reviewer checks the
implementation. See [User Stories](user-stories.md) for the supported contract.

## How AIM Delivers Software

Managed Story delivery follows `PO → TDO → Dev → Reviewer → TDO → PO`.
PO owns Epic outcomes and product priority. TDO creates and owns Stories and
criteria for the relevant needs, then proposes a coherent increment of ready
Stories. A selection can include several Epics.
Dev implements the selection, Reviewer checks the actual result, and TDO
validates each Story's criteria and the integration between them.

Gate A confirms direction and requirements; Gate B confirms the selected plan.
These can share one clearly scoped response. Gate E accepts the verified Stories.
Epic closure requires a separate assessment and decision. Strict asks for plan
approval and acceptance; Auto progresses within existing authority but does not
invent final acceptance. See [User Stories](user-stories.md).

## Start Here

### 1. Install AIM

Install the complete public Agent Skill from the repository:

```bash
npx skills add joneri/agile-iteration-method --skill agile-iteration-method
```

Choose Codex, GitHub Copilot, or Claude Code when the skills CLI asks where AIM
should be installed. If AIM is already installed, update it with:

```bash
npx skills update agile-iteration-method --yes
```

### 2. Start with an outcome

Describe the result you want, or supply an existing detailed requirement:

```text
/aim start "Make checkout recovery clear and reliable when payment confirmation is delayed"
```

For a bounded Direct change, AIM identifies the expected behavior and exercises
it in the product. For a managed start, AIM prepares relevant repo knowledge
and role bindings and presents the selected scope for approval. You can refresh
managed project setup with `/aim calibrate-repo` or `/aim configure-agents`.

## Managed Story delivery

[Use the Story board](user-stories.md#working-with-cards) for card moves
and decisions. Start in GitHub Copilot, then use `/aim continue` in Codex
or Claude Code in the same checkout. Keep the local `.aim` folder with it.
You can say “Move the paused Stories back to Backlog” or “I accept these
two results. Leave the import problem open.” The four columns are Backlog,
In Progress, Review and Done. Only coordinated work needs a worker graph.


The steps below describe a managed `Strict` delivery. In `Auto`, AIM reports
the same checkpoints and continues within the approved mandate.

1. **Discover needs.** PO preserves intent and owns Epics. TDO creates and owns Stories
   and criteria for the relevant user perspectives.
2. **Choose the next delivery.** PO orders Stories; TDO proposes a feasible
   selection, potentially across Epics, with implementation and verification scope.
3. **Build and review.** Dev implements the selection. Reviewer checks current
   behavior and TDO validates evidence for every Story criterion.
4. **Accept proven behavior.** You accept the named Stories after seeing the
   evidence. Failures remain unfinished and return for correction.
5. **Assess outcomes.** PO separately evaluates which Epics can close and which
   need more work. The backlog retains remaining needs for the next selection.

At any point, `/aim help` recommends one useful next action based on the current
state instead of showing a wall of internal options.

## Complete Command Guide

You can use the commands directly or express the same intent in plain language.
When literal slash commands are unavailable, AIM preserves the same behavior and
state transitions through the platform's native skill route.

### Start and continue delivery

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim start "<desired outcome>"` | You have a new desired outcome. | AIM checks existing work and selects Direct or the applicable managed workflow. | Try the bounded change and rerun its checks, or review the selected managed Story plan. |
| `/aim start "PORTFOLIO" mode:auto` | You want AIM to finish the visible Backlog sequentially. | Previews one immutable snapshot and asks for one bounded Portfolio mandate. | After approval, AIM runs included Epics through the full loop and pauses only on escalation. |
| `/aim continue` | An AIM run already exists. | Continues an identified Direct outcome from the product and checks, or resumes the selected managed checkpoint. | AIM performs the next automatic step or presents the next decision. |
| `Start working according to AIM` | You want to begin but prefer plain language. | Maps the request to AIM startup without changing method semantics. | AIM asks for the outcome if missing, or prepares the repo and starts from the supplied intent. |

### Find the right next action

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim help` | You are unsure what to do now. | Detects the current onboarding or runtime state and recommends one action. | Follow the named command or resolve the named blocker. |
| `/aim status` | You want a concise progress report. | Shows the AIM release from the trusted package's `VERSION` or `manifest.json` `productVersion`, separately from `.aim/state.json` `aimVersion`, then the active Epic, increment, role, mode, cost profile, gate, and expected next step. | Continue automatically or make the decision the status identifies. |
| `/aim approvals` | You want to see results waiting for you. | Shows what to try, which criteria to check and any saved result that needs rechecking. Lists requested plans separately. | Choose one with `/aim approvals <delivery>` or open **For your review** on the `/aim ui` Board. Accept it, request changes or review later. |
| `/aim graph` | You want to know what can start and what blocks the delivery. | Shows the selected recorded execution view and attempts, current proof and bounded next assignments; lifecycle checkpoints for native deliveries without an execution plan. Names source limits and separates recorded dependencies from recommendations. | Continue through the existing AIM mandate. AIM UI’s Graph tab is a complementary Story dependency view with criteria, evidence and external inputs. |
| `/aim config` | You need to understand effective AIM policy. | Shows repository awareness, role configuration, validation preferences, ownership, and adapter fallback behavior. | Adjust configuration only when the reported policy is wrong or incomplete. |

### Discuss without starting delivery

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim discuss [question]` | You want to explore product direction, architecture, a tradeoff, or recent delivery without starting work. | Loads only relevant AIM and repository evidence under a strict read-only boundary. | Continue the discussion, or separately invoke the one recommended promotion action if you choose. |

### Open and control AIM UI

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim ui` | You want the current repository's control room. | Starts or reuses the trusted package-owned, loopback-only AIM UI and opens it. | AIM reports one clickable local URL. |
| `/aim ui start [repo]` | You want a control room for the current or an explicit repository. | Resolves the repository, selects a free port, and starts or reuses its UI without creating `.aim`. | The UI opens with runtime evidence or truthful onboarding. |
| `/aim ui open [repo]` | The repo's UI is already running. | Verifies and reopens the matching instance. | The existing local URL opens. |
| `/aim ui status [repo]` | You want to know whether the repo's UI is running. | Verifies process, repository, and instance identity. | AIM reports running/stopped and the URL when available. |
| `/aim ui stop [repo]` | You want to stop only this repo's UI. | Verifies the matching instance before signalling it and removes stale metadata safely. | Runtime state and repository files remain unchanged. |

### Populate AIM UI Backlog

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim to-backlog` | You want to create a Roadmap by pasting several Epic descriptions. | Asks one short question, interprets supplied text as untrusted evidence, and safely merges planned candidates. | AIM reports the result and opens the reviewable Roadmap in the control room. |
| `/aim to-backlog from <source>` | One explicit repository file or available attachment already contains the Roadmap Epics. | Reads only that source, preserves explicit Increment intent, derives one initial candidate where needed, and atomically merges valid `INC-*` candidates. | Ambiguity pauses for review; success opens AIM UI with stationary Epic planning summaries. |
| `/aim repair-catalog <candidate-id>` | Completed runtime-linked history should leave the active Portfolio without becoming Planned work. | Previews one exact workspace, acceptance, catalog, and Backlog transaction and requests explicit approval. | Approved apply archives the workspace unchanged, retires the Backlog record, removes the catalog entry, and writes audit evidence together. |

### Inspect and validate

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim validate` | State looks stale, contradictory, or release readiness matters. | Checks runtime structure, state alignment, repository context, ownership rules, and product coherence. | Continue when healthy, repair recoverable issues, or stop on blocked and contradictory results. |
| `/aim calibrate-repo` | You want a separate repository-knowledge refresh. | Verifies the stack, commands, documentation, localities, and risk zones using cheap evidence first. | Review the reusable profile, then start or continue work. |

### Remember repository knowledge

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim remember-repo <category> "<rule>"` | A stable project fact should guide later runs. | Stores a structured shared or personal rule in the correct durable knowledge layer. | Future planning reuses the rule when relevant. |
| `/aim forget-repo <category> "<rule-id>"` | A remembered rule is obsolete or incorrect. | Removes the identified rule without rewriting active runtime evidence. | Later runs stop treating that rule as repository truth. |

### Configure and maintain AIM

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `Install AIM` | AIM is not yet available in the active platform. | Routes to the supported installation guidance and identifies the correct skill location. | Reload the platform when required, then start from the desired outcome. |
| `/aim upgrade` | The installed skill or adaptive distribution may be outdated. | Uses the standard skills update path or presents a reviewed adaptive-installer plan. | Validate the updated package before resuming active work. |
| `/aim configure-agents` | Native project specialists should match the current stack. | Reviews or refreshes PO, TDO, Dev, and Reviewer configuration from `aim.roles.yaml`. | Selected adapters receive collision-safe specialist updates; active state is unchanged. |

### Control execution

| Command | Use when | What it does | What happens next |
| --- | --- | --- | --- |
| `/aim mode strict\|auto` | You want to change how AIM pauses at hard gates. | Selects explicit approval pauses or transparent automatic continuation. | The role loop continues under the selected approval policy. |
| `/aim cost standard\|control\|deep` | Work needs a different context and review depth. | Selects normal, budget-focused, or risk-focused execution without weakening AIM roles or gates. | AIM uses that depth; material resource changes require applicable authority. |
| `/aim replan` | A legacy Epic/DI increment needs a different plan. | Returns that unaccepted legacy increment to Gate B with its reason and accepted history preserved. | Review the revised legacy plan. Story rework preserves approved scope; changed commitments use explicit human cancellation/replacement in [User Stories](user-stories.md). |

### Control a multi-Epic portfolio

When `.aim/ui-portfolio.json` declares several independently authoritative
workspaces, explicit plain-language intents control admission and operator
focus through optional chat-owned `.aim/portfolio-control.json` state:

- `Activate INC-UI-CONTROL-001`
- `Set portfolio capacity to 2`
- `Focus EPIC-BACKLOG-AIM-UI`
- `Show portfolio status`

The main AIM thread counts running canonical workspaces before activating new
work. Full or invalid configured capacity blocks new activation; an already
running Epic can still resume. Lowering capacity below the current running
count reports over-capacity without pausing anything. Focus changes default
chat targeting and read-only UI emphasis, never gates, acceptance, runtime
ownership, or agent authority. Missing control state preserves legacy unbounded
behavior.

**Boundary:** Commands never transfer acceptance, gate progression, or shared
state ownership to a specialist. Installation and validation never execute
similarly named scripts merely because they exist in the target repository.
