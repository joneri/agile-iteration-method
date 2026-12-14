# Luna Sokoban method pilot

The twelve product trials and twenty-four independent artifact reviews completed
on 13 December 2026. See the [results and limitations](RESULTS-2026-12-13.md)
and [portable summary data](results-2026-12-13.json). Nine final product totals
remain unknown because review coverage was incomplete; no replacement runs or
extra model calls were used to repair assessment formatting.

A preregistered setup for comparing bare Codex, Matt Pocock's engineering skills,
Superpowers and AIM4.9.0. Three fresh projects per assigned method, twelve total.
Preparation is separate from product execution. Infrastructure probes and judge
calibration fixtures are not scored trials.

Each project receives the same [brief](brief.md), six original [levels](levels.json),
neutral Node starter and phase-one review criteria. After its first artifact is
frozen, the same Codex session receives the sealed [follow-up](follow-up.md): add
solution recording/replay while preserving the game, editor and saved data.
The [rubric](rubric.json) fixes individual requirements and scoring before builds.

All builders, children and external judges use `gpt-6-luna/high`. This is the
latest Luna family exposed by the local account catalog at preparation time;
it is a model identifier, not an independently attested immutable weight snapshot.
No automatic model escalation or replacement trial is allowed.

## Fixed conditions

- 45 minutes for phase one, 15 for phase two. Early actual root completion ends
  a phase. The clock includes method setup within the project, planning,
  implementation, children, internal review and corrections. Shared image and
  method installation are prepared before the clock, equally for each arm.
- One trial at a time; each has two CPUs, 2GiB RAM and up to three concurrent
  children. Trial ordering is randomized within three complete method blocks.
- Identical Codex0.160.0, Playwright1.57.0, Chromium, Python, Git and Node image.
  The actual built image ID is frozen. A rebuild requires a newly frozen bundle;
  the Dockerfile alone does not reproduce every apt/transitive package byte.
- Fresh container, home, Git repository, memory and skill set per project.
  Only its assigned method, workspace and phase inputs are mounted. Bare Codex
  has no added or bundled skills. No host configuration, histories or services
  are inherited. Same account-level/system policies apply to every arm.
- Method source snapshots are immutable and pinned in [methods.json](methods.json):
  [Pocock26fa27a](https://github.com/mattpocock/skills/commit/26fa27ad68141638ee4bc87a99b37dbca79a13da),
  [Superpowers7.1.0/522986d](https://github.com/obra/superpowers/commit/522986dabe61efd8bee711a6ffe30df679cf6195),
  [AIM4.9.0/45d4ca3](https://github.com/joneri/agile-iteration-method/commit/45d4ca3d0d122d926b04558f7cd34de15afce774).
  Wrappers select each method's applicable workflow; they do not supply a game
  architecture. Assigned-arm results retain method deviations and failures.

The starter is created by a deterministic controller, without model-generated
architecture or coaching. Every project then starts with a fresh Luna Codex
session, the common request and its assigned method invocation.

## Evaluation and resource observations

After all builds, a fresh bare Luna judge receives each anonymous artifact plus
only the [domain/code judge skill](judge-skill/SKILL.md), relevant brief, rubric
and independent rule oracle. It plays Chromium at1280×800 and390×844, checks
keyboard/touch/editor/storage journeys and inspects source separately. Phase two
also gets the paired anonymous baseline for same-origin saved-data regression.
No external judge feedback reaches a builder. Scores lock before method labels
are joined. Source/UI fingerprints can still reveal identity; blinding is attempted.
A single model judge is an assessment, not expert ground truth. Optional blind
owner play is separate calibration, never inferred owner acceptance.

Product quality and code quality each have their own100-point scale. Every
mandatory behavior has a pass/partial/fail/not_observed record. Missing observation
keeps the affected score unknown. Critical failures remain visible beside totals;
framework adherence, test count and documentation volume earn no points.
Report all twelve individual outcomes, both phases, regressions, median/range,
missing evidence and deviations. With n=3 this is a descriptive pilot, not proof
of general superiority or significance.

Raw root/child logs and observed token totals are retained separately from wall
clock. Cached input is a subset of input; phase-two telemetry is cumulative,
not additive to phase one. Unknown usage stays unknown. Equal time limits do
not mean equal tokens or dollar cost. Explicit model defaults and a live log
watcher detect substitutions; final client metadata must verify every session.
Provider internals and inaccessible calls remain unverified. Network access is
equal; fetching other methods/solutions is prohibited and audited when observable,
not claimed to be an absolute information-flow guarantee.

## Prepare and execute

Use local clean checkouts containing the pinned upstream revisions. No global
skill installation changes are needed. Build the shared environment:

```sh
docker build --build-arg BASE_IMAGE=mcr.microsoft.com/playwright@sha256:3bed4b1a12f2338642f3d8cba28e291deef3c66bd4a964bbeb3e57bbff511dbd -t aim-luna-matchup:20261212 experiments/luna-sokoban
python3 experiments/luna-sokoban/run.py prepare --output output/luna-sokoban-2026-12-12-final --pocock /path/to/pocock-skills --superpowers /path/to/superpowers
```

Run the frozen controller from the prepared bundle. Existing Codex login is
mounted read-only, never placed in the frozen package or anonymous artifacts.
After containers are removed, bind-target placeholders/auth scratch are removed
from their controlled homes. Do not publish raw homes/logs without inspection.

```sh
python3 output/luna-sokoban-2026-12-12-final/control/run.py verify --output output/luna-sokoban-2026-12-12-final
python3 output/luna-sokoban-2026-12-12-final/control/run.py smoke --output output/luna-sokoban-2026-12-12-final --auth /path/to/existing/codex/auth.json
python3 output/luna-sokoban-2026-12-12-final/control/run.py run-all --output output/luna-sokoban-2026-12-12-final --auth /path/to/existing/codex/auth.json
python3 output/luna-sokoban-2026-12-12-final/control/run.py export --output output/luna-sokoban-2026-12-12-final
python3 output/luna-sokoban-2026-12-12-final/control/run.py judge-all --output output/luna-sokoban-2026-12-12-final --auth /path/to/existing/codex/auth.json
python3 output/luna-sokoban-2026-12-12-final/control/run.py report --output output/luna-sokoban-2026-12-12-final
```

A successful smoke must verify a real Luna root/child, browser action, mounted
input change and same-session resume for this bundle before product dispatch.
Source/input modifications reject; interrupted or invalid attempts remain history.
Infrastructure/model incidents stop further starts without silently consuming
replacement trials. `run --id run-01` and `judge --id artifact-NNN` permit bounded
individual execution under the same campaign lock. No command supplies human
product acceptance or publishes anything externally.

Controller checks: `python3 -m unittest discover -s tests -p test_luna_sokoban.py`.
The full frozen protocol is in [protocol.json](protocol.json). The local prepared
bundle's manifest/readiness and execution receipts establish what actually ran.
