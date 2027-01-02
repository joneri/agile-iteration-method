# Agile Iteration Method (AIM) 5.7.1

![AIM - Agile Iteration Method](github-pages/assets/images/aim-5-preview.png)

**You set the goal. AIM adapts.** Once AIM is loaded in your project, tell it what someone should be able to do. AIM checks what’s available, chooses how to build and test the change, and shows you how to try it. You don’t need to pick a workflow or a team size.

**AIM automatically adapts its [specialists](#project-specialists) to your project.** When you start coordinated work, AIM uses your project’s tools, instructions and tests to match available skills to each of its four roles.

Open an empty folder in Codex or the Code tab in Claude Desktop. [Set up AIM](#install), then try this in the project chat.

> /aim start "Build a small browser to-do list from scratch. Let me add tasks, mark them done and remove them. Make it usable on a phone and show me how to open it."

If your chat doesn’t recognize `/aim`, ask “Use AIM to build…” with the same goal. Open the app, add “Buy milk” and “Call Alex”, mark only “Buy milk” done and remove it. In our browser test, “Call Alex” stayed on the list, unchecked.

[Improve an existing project in AIM School](https://joneri.github.io/agile-iteration-method/school.html#improve-project) · [Build your first app](https://joneri.github.io/agile-iteration-method/school.html#build-project) · [Watch Jonas introduce AIM 5](https://joneri.github.io/agile-iteration-method/#film) · [What AIM can check](docs/product/what-is-aim.md#ambition-executable-checks-and-judgment)

## Install

**Start in desktop chat.** In Claude Code Desktop, select Code and open your local project folder. In Codex Desktop, choose Codex in the ChatGPT desktop app and open the folder. [Follow the setup prompt in AIM School](https://joneri.github.io/agile-iteration-method/school.html#real-projects). Once the agent can read AIM, describe the outcome in one sentence. If slash commands are unavailable, ask in plain language to use the agile-iteration-method skill.

**Existing codebase?** [Unity Version Control or no Git](docs/product/without-git.md) · See [Use AIM in an existing repository](docs/product/existing-repositories.md) for managed calibration, project-specific PO/TDO/Dev/Reviewer skills and delivery.

<details>
<summary>Terminal setup, updates and other installation options</summary>

[![skills.sh](https://skills.sh/b/joneri/agile-iteration-method)](https://skills.sh/joneri/agile-iteration-method)

```bash
npx skills add joneri/agile-iteration-method --skill agile-iteration-method
```

Select your agent and project. The standalone skill uses Node.js/npm for installation and Python 3 for local helpers. You can also copy [the agent setup instructions](github-pages/assets/aim-install-agent.txt).

Target one supported agent explicitly when needed:

```bash
# Codex
npx skills add joneri/agile-iteration-method --skill agile-iteration-method --agent codex --yes

# GitHub Copilot
npx skills add joneri/agile-iteration-method --skill agile-iteration-method --agent github-copilot --yes

# Claude Code
npx skills add joneri/agile-iteration-method --skill agile-iteration-method --agent claude-code --yes
```

Update an installed public skill with:

```bash
npx skills update agile-iteration-method --yes
```

For a pinned version, follow the [verified installation guide](docs/workflow/version-and-installation.md#verified-installation-from-a-pinned-release). It checks the skill before and after installation or update.

The adaptive AIM installer remains available when you want reviewed repository calibration, native project specialists, or a broader supplier-specific footprint. Clone the public source so you can inspect exactly what will run:

```bash
git clone --depth 1 https://github.com/joneri/agile-iteration-method.git aim-source
cd aim-source
python3 scripts/aim_install.py --dry-run
```

Review the source and preview, then rerun with `--apply` only when the plan is correct. The installer asks for a repository and the adapters you use. Native project specialists can also be refreshed later through `/aim configure-agents` from `aim.roles.yaml`.

For an existing adaptive installation, use `/aim upgrade`.

</details>

## Start

In an existing project, describe the user action and any important limit.

```text
/aim start "Let customers correct a delivery address before dispatch."
```

AIM looks for the existing order flow and checks that the change respects the dispatch rule. Try editing an address before dispatch, reopen the order to check the new address, then verify you can’t change it after dispatch. Tell AIM if a step fails.

### Project specialists

The four roles stay the same across projects. The Product Owner defines the outcome, the Technical Delivery Owner plans the work, the Developer builds it and the Reviewer checks the result.

For example, a Reviewer on a Unity game could use the project’s balance tests to check how long it takes to earn an upgrade. On a web store, the same role could use browser tests to check that retrying a payment creates only one order.

When you start a managed delivery, AIM automatically configures missing specialists and updates skill assignments that no longer fit. It respects your permissions and keeps your custom settings. In an empty repository, AIM starts with your goal and bundled skills, then verifies its assumptions as the project takes shape.

If your setup uses `aim.roles.yaml`, you can inspect and edit each role’s expertise there. Use `/aim configure-agents` for a separate refresh. [See a generated role profile before and after](examples/score-cue/) · [How AIM configures project specialists](docs/workflow/project-agent-configuration.md)

### Project knowledge and progress

Use `/aim calibrate-repo` to refresh AIM’s understanding of the repository. To keep a project rule for later runs, try `/aim remember-repo habits "Keep user-facing language direct and calm."`

On either path, AIM can use affected files and a technical question to find relevant project skills, tests and bounded shared advice. A focused search returns at most one prior lesson to check against the current product. [How AIM chooses checks](docs/workflow/engineering-delivery.md#choose-checks-for-the-current-risk)

Projects with standing obligations can opt into [required project checks](docs/workflow/project-checks.md). Native verifies their coverage before freezing a plan. Direct surfaces them alongside existing checks.

AIM can bring up earlier project findings when a similar risk returns. Ask “What did we miss here?” or use `/aim reflect` for a read-only review of this project. No manual reflection step is needed.

Start in GitHub Copilot, run `/aim continue` in Codex and finish in Claude Code. Use the same checkout with its local `.aim` state. A fresh clone alone won’t carry it.

Already using Trello, GitHub Issues, Asana or ChatGPT Plans? [Start with one card](https://joneri.github.io/agile-iteration-method/school.html#project-byob). Say “Read this card and show me the current requirements and status before changing anything.” With a connected backlog, AIM checks what it can update and verifies permitted writes. [How Universal BYOB handles conflicts](docs/workflow/user-stories.md#bring-your-own-backlog-byob)

[Backlog, In Progress, Review and Done](docs/workflow/user-stories.md#working-with-cards) track each Story independently. Move several cards together while others work on unrelated cards. Pausing preserves checks and decisions. For example, “I accept the map and inventory. Keep the bridge fix open.” Ship Auto can finish delegated technical work.

## How much feedback do you want to give?

AIM normally works toward the whole agreed result (**Ship**). To steer along the way, say “Show me the first working part so I can try it before you continue” (**Loop**). Both include independent review in managed work. Strict/Auto controls approvals separately.

For larger requests AIM can build fare rules and discounts in parallel, then check that a saved ticket charges the right price. You review the complete result once. AIM uses available workers only when the work, host and budget allow it. [How AIM coordinates independent work](docs/workflow/native-orchestration.md#schedule-the-next-useful-work)

Optional · [Ask about cost before work starts](https://joneri.github.io/agile-iteration-method/school.html#project-budget). Use one model throughout or [let AIM choose for each role](docs/workflow/model-pools.md#choose-a-model-for-the-work). [Track usage](docs/workflow/model-pools.md#compare-usage-by-role) and [set aside credits for review](docs/workflow/model-pools.md#share-one-credit-budget). Writers can [test smaller steps](docs/workflow/model-pools.md#compare-checkpoints-for-one-writer) before a fresh reviewer [checks the behavior](docs/workflow/native-orchestration.md#check-the-behavior) on screen and in exported files.

You can also ask for [independent Stories in parallel](docs/workflow/user-stories.md#parallel-stories). For example, “Keep working on calendar reminders and start CSV export too. I want to try each separately.” Each can pause, pass review and get your approval in either order. AIM coordinates overlapping edits.

When AIM asks about a verified result, try it and choose **accept**, **request changes** or **review later**. Acceptance records the version that met your criteria and moves its Stories to Done. Publishing and installing still need their own authority. Find outstanding results with `/aim approvals` or open **For your review** on the `/aim ui` Board. You can keep working on other Stories.

For work split across owners, [Native orchestration](docs/workflow/native-orchestration.md) records responsibilities, dependencies and progress across restarts. Existing approved plans retain their behavior.

[See what else you can ask AIM to do](https://joneri.github.io/agile-iteration-method/school.html#learn-features). Only a human can explicitly delegate owner decisions. See [delivery and owner contracts](docs/workflow/user-stories.md).

## How AIM works

AIM can choose **Direct** for a bounded change. One author makes the important user action repeatable, builds the change and tries it through the real product. A consequential risk calls for an independent reviewer when available within the mandate.

**Native** coordinates work when responsibilities are split or decisions need a durable record. Run `/aim ui` to follow **User Stories as moving cards**, with Epic context and individual evidence.

Use `/aim graph` or the UI's **Graph** tab to see what can start, what blocks the delivery, and which proof needs updating. [How AIM Graph works](docs/workflow/adaptive-execution.md#aim-graph).

Existing Epic/Increment work keeps its original state and approvals in Delivery control. Nothing is automatically migrated or relabelled. See [the requirements model](docs/workflow/user-stories.md).

In managed work, `Strict` asks the designated owner for plan approval and acceptance. `Auto` progresses within existing authority, returning for changed scope, risk or final acceptance. [Responsibilities and decision points](docs/workflow/user-stories.md)

## Project knowledge and state

| Surface | Purpose |
| --- | --- |
| `docs/workflow/agile-iteration-method.md` | canonical AIM method |
| `aim.profile.yaml` | reusable repository knowledge |
| `aim.roles.yaml` | project-specific PO, TDO, Dev, and Reviewer expertise |
| `.aim/` | active local runtime state and review evidence |

The standard installation adds the selected supplier skills and native project specialists. It never needs to create `AGENTS.md` or `CLAUDE.md`.

## Native adapters

| Platform | AIM skill | Project specialists |
| --- | --- | --- |
| Codex | `~/.agents/skills/agile-iteration-method/` | `.codex/agents/aim-*.toml` |
| Claude Code | `.claude/skills/aim/` | `.claude/agents/aim-*.md` |
| GitHub Copilot | `.github/skills/aim/` | `.github/agents/aim-*.agent.md` |

All adapters share the same workflow selection, ownership rules and `/aim` commands. Each platform’s agent files load the same project role definitions from `aim.roles.yaml`.

## Write for the intended audience

Give people the information and starting data they need to act. For context-dependent first use or handoffs, [cold start review](docs/workflow/engineering-delivery.md#cold-start-review) asks a fresh observer to try the actual entry before seeing internal requirements. For example, a new account needs sample invoices or instructions to create them before a first export can demonstrate the promised totals.

AIM instructs agents to apply **audience-context integrity**: write the intended current meaning for the reader, and keep private conversations, rejected drafts, prompts, AI mistakes, and review feedback out of product copy, UI, code comments, and documentation. Changelogs and other intentionally historical artifacts keep the history their audience actually needs.

## What is new in AIM 5

- [Direct](docs/workflow/direct-delivery.md) brings four engineering perspectives to one author. A real user journey can expose mistakes that isolated checks miss. Verify the first save with a separate reader and use the result before reloading.
- [Native](docs/workflow/native-orchestration.md) keeps recorded decisions and review history when a change interrupts an assessment. Resolve the affected attempt, refresh stale checks and continue inside the existing limits.
- [Shared engineering checks](docs/workflow/engineering-delivery.md) connect both routes to Localities, project skills, tests and lessons that still apply.

[Feature guide](docs/product/features.md) · [Read the release notes](CHANGELOG.md) · [See the Sokoban comparison from the film](docs/features/aim-5-sokoban.md)

## What the Enigma results show

The October 2026 Enigma product assessment scored **96.5/100**, against the historical reference's **93.5/100**. The simulator passed **123/123** reference vectors, all **9/9** positive search cases passed, and all **114/114** returned candidates were independently validated. This is one assisted run with GPT-6 Luna High; the actual tested build and every retained earlier result are identified in the [Enigma evaluation](docs/features/aim-enigma-evaluation.md).

The product score does not establish general superiority, lower cost or completion of all method goals. The run missed one internal latency target and did not finish its native delivery. Both whole-workflow administration reduction targets remain unproved. The [historical paired study](docs/features/aim-3.2-enigma-case.md) remains available with its original evidence.

## Versions and compatibility

See [VERSION](VERSION) for the current release and [CHANGELOG.md](CHANGELOG.md) for changes. Product versions and runtime/schema contracts are separate. Upgrades preserve active work and accepted evidence.
