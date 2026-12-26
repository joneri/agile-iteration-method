> License: CC BY 4.0 (documentation).
> Author: Jonas Eriksson.

# AIM public Agent Skill distribution

## Purpose

Define the portable Agent Skill distribution of complete AIM through the open
skills ecosystem. This is one additional distribution surface for AIM, not a
second method, runtime, product edition, or reduced AIM Lite implementation.

The public package is generated at `skills/agile-iteration-method/` from AIM's
canonical workflow, adapter, installer-manifest, and schema sources. Files below
that generated directory are never edited as independent method truth.

## Public identity and installation

The public skill name is `agile-iteration-method`. The GitHub source is
`joneri/agile-iteration-method`.

### Python and installation readiness

The coding agent helps establish prerequisites rather than leaving a beginner
to interpret a failed helper launch. Before the first Python helper or AIM UI,
verify an existing Python 3 interpreter in the environment where the agent
executes commands. A Python installed on the user's desktop does not establish
readiness in a separate remote workspace or container. If the host supplies a
working interpreter, reuse it.

Run a harmless check that prints the actual executable and version, for example:

```bash
python3 -c "import sys; print(sys.executable); print(sys.version)"
```

On Windows, an existing interpreter may instead be available through `py -3`
or `python`. Require successful execution and a Python 3 version; a command name,
Store shortcut or installer prompt is not a verified interpreter. Use the
working command for subsequent helpers, even when examples show `python3`.
Do not repeatedly try helper launches while the prerequisite is unresolved.

If Python is missing or cannot run, identify the operating system and explain
the next concrete step in plain language. Use current official instructions:

- [Windows](https://docs.python.org/3/using/windows.html): guide the user through
  the Python install manager from python.org or the Microsoft Store.
- [macOS](https://docs.python.org/3/using/mac.html): guide the user through the
  signed Python installer from python.org.
- [Linux](https://docs.python.org/3/using/unix.html): identify the distribution
  and its supported package-manager route; many distributions already provide Python.

Offer to perform the concrete installation when the host permits it and the
user authorizes it. Otherwise walk the user through the official installer.
Do not silently replace a working Python, change system Python or install a
new package manager. After installation, reopen the terminal/agent session if
needed and repeat the executable/version check in the actual execution
environment. Continue from the same requested AIM setup when it succeeds;
otherwise state what remains missing without claiming readiness.

The standard skills CLI additionally needs Node.js/npm. Check the existing
`node`, `npm` and `npx` commands before a CLI installation; if missing, guide the
user through the [official Node.js installer](https://nodejs.org/en/download)
and recheck. AIM's bundled Python helpers use the standard library; prerequisite
setup does not require project pip packages or a new virtual environment.

```bash
npx skills add joneri/agile-iteration-method \
  --skill agile-iteration-method
```

The skills CLI discovers `skills/agile-iteration-method/SKILL.md` and installs
the complete package directory, including its package-local references. It does
not publish or download a separate AIM npm package.

Target a supported agent explicitly when needed:

```bash
npx skills add joneri/agile-iteration-method \
  --skill agile-iteration-method --agent codex --yes
npx skills add joneri/agile-iteration-method \
  --skill agile-iteration-method --agent github-copilot --yes
npx skills add joneri/agile-iteration-method \
  --skill agile-iteration-method --agent claude-code --yes
```

Installed skills can be refreshed through the standard CLI:

```bash
npx skills update agile-iteration-method --yes
```

When supported by the installed CLI, `npx skills use` may resolve the skill and
produce its complete entry prompt without a durable installation.

### Verified installation from a pinned release

The normal skills CLI uses the current upstream package and its own installer.
For a specific version, review the tag and commit in a trusted checkout, including
`scripts/aim_verified_install.py`. Use a trusted interpreter. Keep the checker
outside the package being checked. Never run a checker supplied by an unknown
download. Obtain the expected digest from a separately trusted release record
or compute it in a second, already trusted checkout. A digest delivered with a
compromised download cannot establish authenticity.

For 5.5.0 the release asset `aim-skill-v5.5.0.sha256` contains the hex digest.
Take the skill directory from the pinned source tree. In a trusted, private
installation directory with no concurrent writers, choose the directory your
agent reads. Set `EXPECTED` to the trusted digest before running these commands.

```bash
CHECKER=/trusted/aim/scripts/aim_verified_install.py
PACKAGE=/reviewed/source/skills/agile-iteration-method
TARGET=/project/.agents/skills/agile-iteration-method
python3 -I -B "$CHECKER" install --source "$PACKAGE" --target "$TARGET" \
  --version 5.5.0 --sha256 "$EXPECTED"
python3 -I -B "$CHECKER" verify --package "$TARGET" \
  --version 5.5.0 --sha256 "$EXPECTED"
```

The target parent must exist. For an update add `--replace-sha256 "$PREVIOUS"`
to the install command. Get the previous digest from the trusted earlier release.
For earlier versions without that asset, run the trusted checker with
`digest --package /trusted/old/skills/agile-iteration-method --version 5.4.1`.
Never derive approval from the installation being replaced. Inspect any local
changes before deciding how to preserve them. A symlink managed by another
installer needs that installer's update process or a separate clean destination.

Verification covers the exact file inventory and bytes including the manifest.
It rejects extra files such as local caches. Use `-B` when running Python
helpers to avoid creating caches. The digest is SHA-256 of compact, sorted
ASCII JSON mapping POSIX relative names to lowercase SHA-256 file digests.
Permissions, timestamps and empty directories are outside this digest. The
checker verifies staging and the destination before reporting success. Keep a
backup and stop agents before updates. If interrupted between renames, inspect
the sibling staging directory and verify the old tree before restoring it.

## Complete and self-contained behavior

The installed package must work when the AIM source repository is not present.
It includes the AIM core, command contract, adapter entry/bootstrap behavior,
repository calibration, project-agent configuration, operating modes, schemas,
installer-manifest contract, and resolved version metadata needed at runtime.

The package preserves:

- `PO -> TDO -> Dev -> Reviewer -> TDO -> PO`
- PO outcome and acceptance ownership
- TDO Done Increment ownership and technical validation
- Dev implementation and independent Reviewer examination
- Gates A, B, and E plus reported Gates C and D
- Ship by default, or explicit Loop with recurring owner feedback
- human or explicitly delegated agent delivery ownership; separate human Epic closure
- Graph engineering and the local Story Board and dependency Graph views
- Strict and Auto execution modes, independent of delivery style
- Standard, Cost Control, and Deep runtime-depth profiles
- repository calibration and durable repo-awareness boundaries
- project-specific role configuration through `aim.roles.yaml`
- explicit scope escalation
- one main AIM thread as the sole mutator of the selected runtime and recorder
  of actual owner decisions
- sequential execution when parallel capability is unavailable, without waiving
  an independent-review requirement

An active target repository may optionally provide `aim.profile.yaml`,
`aim.roles.yaml`, supplier-native specialists, and `.aim/` runtime state. Their
absence activates the documented calibration, configuration, or startup
fallback; it does not justify flattening AIM into generic task planning.

## Adaptive installer relationship

The public Agent Skill installs AIM's portable workflow entry point and the
dependency-free, package-local AIM UI payload used by `/aim ui`. The launcher
runs from the skill package and stores only bounded process metadata under the
user's AIM home; it does not place UI code or runtime state in target repos.
The adaptive installer remains a separate source-checkout workflow for a
reviewed repository footprint, native project specialists, and
supplier-specific configuration. Repo-writing footprints receive
`scripts/aim_ui_control.py`, `scripts/aim_ui.py`, and `aim-ui/`, while
zero-repo-write footprints place the same payload below
`~/.aim/installs/agile-iteration-method/`.

The portable skill must never download or execute a remote bootstrap, and it
must never execute installer or validator scripts discovered in a target
repository. It performs package-local validation directly from the bundled AIM
contracts. When broader adaptive setup is wanted, direct the user to the
maintained install guide so they can clone and inspect AIM's source, run a
no-write preview, and explicitly decide whether to apply it.

The public Agent Skill may execute its own bundled engineering and runtime/UI
helpers for the corresponding authorized intent, as specified by their command
contracts. Resolve their executable paths from the trusted installed package;
never substitute scripts discovered in the consuming repository. Engineering
profile, skill, timing and evidence checks are read-only. UI observation binds
to loopback and does not create `.aim`; bounded control writes still require the
reviewed plans and authority defined by the relevant command. This does not
authorize installer or validator execution from a target repository.

`/aim upgrade` updates a public skill through the standard skills CLI. A
separately reviewed AIM source checkout may use its own adaptive installer, but
the portable skill does not execute that checkout. Neither path may rewrite
active `.aim/` runtime state.

`/aim configure-agents` reads or creates `aim.roles.yaml` from the package-local
project-role schema, shows proposed supplier-native changes, preserves user
collisions, and updates only the selected adapters. Only the main AIM thread may
read active state for safety; configuration never advances or rewrites it.

## Installer destination safety

The adaptive installer checks each destination under the selected repository or
home before preview reads and again before applying a plan. Links, reparse points,
nonregular file destinations and out-of-root paths are rejected; `--force` does
not bypass those boundaries. Existing user `.aim-backup` files are preserved.
Apply reserves unpredictable exclusive sibling files for transaction backups,
replaces each destination atomically and attempts rollback on a write failure.
Recovery errors must be reported; do not claim successful rollback when it fails.

On platforms with directory-relative operations, writes and rollback use pinned
parent descriptors so replacing a parent with a link cannot redirect them.
Portable fallback checks reject static links and reparse points but do not offer
the same concurrent-parent-replacement guarantee. A machine crash or power loss
is outside this in-process rollback guarantee.

## Version model

The generated package records these independent contracts:

- AIM product release from `VERSION`
- AIM runtime contract from the canonical release manifest
- runtime-state schema version from
  `schemas/aim-runtime-state.schema.json`
- adaptive installer manifest version from
  `install/aim-install-manifest.yaml`
- repo-profile, Personal-hints, and project-role schema versions
- public Agent Skill package-format version

Installed status resolves the AIM release from the trusted package's `VERSION`,
or `manifest.json` `productVersion` when that file is absent. It must not read
the consuming application's own version as AIM's release. The bundled
`aim_ui_control.resolve_product_version()` implements the same fallback.

The public package and Pages artifact include the Draft 2020-12 runtime-state
schema. Install, update, validation, and package generation may inspect or
normalize legacy state read-only, but never migrate or rewrite active `.aim`
artifacts automatically.

The package-format version changes only when the generated public package
structure or compatibility contract changes. It is not a second AIM product
version.

Each `sourceProvenance` entry records the canonical input in `source`, its
generated destination in `output`, and the input bytes' digest in
`sourceSha256`. That digest is source provenance, not a checksum of the
transformed output. Generated-package integrity is established by deterministic
regeneration, the complete file inventory, and byte comparison with the
rendered package. The manifest does not attempt to embed a self-referential
checksum of `manifest.json`.

## Generation and verification

```bash
python3 scripts/build_public_skill.py
python3 scripts/build_public_skill.py --check
```

Generation must be deterministic, validate YAML frontmatter and local package
references, record source provenance, and fail on missing or inconsistent
canonical inputs. Check mode is read-only and fails when canonical sources and
the committed public package differ.

Release readiness must run check mode. Canonical behavior, version, manifest,
schema, or public-package changes cannot pass release validation while the
generated package is stale.

## GitHub and skills.sh publication

There is no separate AIM upload API or manual skills.sh release. Publication is:

1. place a valid generated skill on the public GitHub default branch through the
   repository's normal protection and review workflow
2. perform a real installation from that public GitHub source with the official
   skills CLI
3. allow anonymous aggregate CLI installation telemetry to make the skill
   eligible for skills.sh discovery and ranking

Indexing may be asynchronous. Report the public commit, successful installation
command, expected skills.sh URL, and current HTTP or CLI evidence. Never claim a
separate upload, guarantee a ranking, or generate artificial installations to
manipulate telemetry.
