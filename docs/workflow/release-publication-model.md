> License: CC BY 4.0 (documentation).
> Author: Jonas Eriksson.

# AIM Release And Publication Model

## Purpose

Define the canonical boundary between flexible local development and validated
public publication. Local work may be incomplete or temporarily broken. Public
Pages and release artifacts may not.

## Canonical Public Origin

The AIM GitHub Pages origin is:

```text
https://joneri.github.io/agile-iteration-method/
```

Published JSON Schema IDs use stable paths below that origin:

```text
https://joneri.github.io/agile-iteration-method/schemas/aim-repo-profile.schema.json
https://joneri.github.io/agile-iteration-method/schemas/aim-personal-hints.schema.json
https://joneri.github.io/agile-iteration-method/schemas/aim-runtime-state.schema.json
```

Schema `$id` values, source files, and assembled artifact paths must agree.

## Required Release Gate

`.github/workflows/release-readiness.yml` is the reusable release gate. It must
pass:

1. Python compilation
2. all committed tests
3. AIM validator health and release readiness in `--release` mode
4. schema structure and public-ID checks
5. installer and adapter package integrity
6. deterministic public artifact assembly and revalidation
7. deterministic public Agent Skill drift checks and isolated official skills
   CLI discovery/install validation
8. security review of the release inputs, findings and remaining risks

### Security review for every release

1. Compare the current [Socket report](https://www.skills.sh/joneri/agile-iteration-method/agile-iteration-method/security/socket)
   and [Snyk report](https://www.skills.sh/joneri/agile-iteration-method/agile-iteration-method/security/snyk)
   with the previous inventory. Check new dependencies, process permissions,
   imported content, cleanup, package changes and reports received directly.
   Record all finding IDs in `docs/security/findings.json`. Keep earlier findings
   until their disposition is explained. Document dates and coverage gaps.
   A catalog scan can predate the candidate.
2. Review every ID against the candidate. In `docs/security/release-review.json`
   identify the version, reviewer, review date, evidence, rationale and residual
   risk. Use `mitigated` or `false-positive` only with supporting evidence.
   An unresolved risk blocks release unless an authorized maintainer accepts
   a justified `exception` with a named owner and future expiry. Reassess it
   on every release and before expiry. Record the decision in review evidence.
3. After building the skill and inspecting the diff, run
   `python3 scripts/aim_security_review.py fingerprint`. Record the reviewed
   digest in `sourceSha256` and run `python3 scripts/aim_security_review.py check`.
   Repeat review when inputs change. The gate checks local evidence and the
   inventory. Maintainers must verify report freshness, completeness and
   reviewer authority independently. The gate cannot authenticate a reviewer
   or discover unreported findings.

The workflow supports both `workflow_call` and `workflow_dispatch`. Pages calls
it before build. Maintainers may run it independently before a release.

`--release` mode treats the intentionally untracked local `.aim/` workspace as
optional while preserving product, schema, installer, adapter, coherence, and
publication checks. Normal validator mode still checks local resume state.

Release-gate failure does not prevent local edits, local tests, or local AIM
loops. It prevents public publication.

## Public Agent Skill

`skills/agile-iteration-method/` is AIM's portable Agent Skill distribution.
It is generated from canonical AIM sources by
`scripts/build_public_skill.py`; it is not an independently edited method
surface. Release readiness runs `python3 scripts/build_public_skill.py --check`
and rejects missing files, invalid frontmatter, local-reference drift,
inconsistent versions, non-deterministic output, or canonical changes that were
not regenerated.

The release gate also uses the pinned current official skills CLI to validate
repository discovery, copied project installs for Codex, GitHub Copilot, and
Claude Code, package closure, and `skills use` prompt generation in isolated
temporary repositories. Test installations disable telemetry and do not modify
the AIM development repository.

Publishing the skill requires no separate npm package or skills.sh upload. A
valid package on the public GitHub default branch plus one genuine installation
through the official CLI makes it eligible for skills.sh discovery. Anonymous
aggregate install telemetry may be indexed asynchronously and must never be
artificially inflated.

### Verify the skills.sh listing after publication

After a stable GitHub Release is published, `release.yml` calls
`skills-catalog.yml` with read-only access. The public installer follows the
default branch, so the workflow checks that its version and complete skill
directory match the release tag. It skips prereleases and superseded versions.

If the catalog package is missing or stale, only the attempt that created the
release can perform one isolated installation from the public repository.
It uses the official CLI with its normal reporting and respects telemetry
opt-outs. No project data, GitHub token or global installation is needed.
The installer result must match the checked package. The normal readiness
tests continue to disable telemetry.

The catalog is asynchronous. AIM compares every downloaded file with the
release and the wording of the visible and expanded presentation with
`SKILL.md`. It retries reads for about six minutes. A stale or unavailable
listing fails the catalog check after publication. The GitHub release and
Pages deployment remain independent of the listing.

To recheck, run **Verify AIM on skills.sh** in Actions or run
`python3 scripts/sync_skills_catalog.py` from the matching checkout. Both
are read-only. If the catalog still differs, inspect the
[listing](https://www.skills.sh/joneri/agile-iteration-method/agile-iteration-method)
and the catalog download before diagnosing indexing or a change in page markup.

## Homepage feature highlights

Keep five or six recent stories in the homepage `.news-stack`. Put the newest
feature first and keep each feature’s original release date, version and link.
Only the first card starts without `inert` so its link works without JavaScript.

When a seventh story is available, compare the six older stories. Retire the
one that adds least for a visitor, giving preference to a distinct task, a
clear benefit and a useful example to try. Keep the original article and
release history. The oldest feature can stay if it still offers more value.

Run `node tests/home_news.cjs http://127.0.0.1:8080/` with Playwright and a
local site preview. Check the upward reveal, links and controls on a phone
and desktop. Refresh the public guidance review after checking the copy.

## Public guidance review

Every AIM release includes a review of the homepage and AIM School. The record
at `github-pages/assets/aim-guidance-review.json` binds the exact product version,
review date, `index.html`, `school.html` and the named canonical source inputs.
It also retains short assessments of these seven teaching topics:

1. Installation, updates and starting from an empty or existing repository.
2. Ship/Loop and Strict/Auto, including the actual defaults.
3. Graph engineering, assignments, host capabilities and follow-up.
4. Delegated decisions, resource renewal and reserved human acceptance.
5. Resource accounting, cost profiles and limits across agents.
6. Independent review, integrated checks and acceptance of the actual result.
7. Optional model examples and the provenance and limits of public evidence.

Before refreshing the record, compare the release changes with the affected
lessons, startup prompts and website claims. Correct any stale instructions;
try changed command/prompt examples through the supported entry path. Update
the visible school edition and review date when reviewing for a new version.
Check changed rendered content on desktop and mobile, and use independent
review for material changes. Reuse still-current assessments and evidence;
the checklist does not require a full course rewrite or repeated benchmarks.

Keep model recipes conditional on the actual host and account. An observed
working arrangement is not a general cost guarantee. Keep historical test-build
versions, dates, scores, failures and UI-capture labels attached to their original
evidence; a new product release never inherits a new measured result.

The documentation audit and publication source check reject a missing review,
wrong version, changed page or source bytes, or incomplete assessments. The
assembled artifact contains the same review record and verifies its page hashes
without requiring the source checkout. Both Pages and tagged-release workflows
already depend on these gates. Changing the version label alone is insufficient.

Fingerprints detect stale inputs; they do not authenticate a reviewer or prove
semantic correctness. Refresh them only after the actual review and record its
observations through the normal AIM/project review evidence. This release-time
check uses the existing workflow, without a separate polling service or approval
round for each page.

For the homepage's first request, run `node tests/first_request.cjs <local-preview-url>`
with Playwright Chromium against the built site. Check both rendered widths.
Give the entry to a fresh visitor and only the clipboard to a clean coding
agent in the advertised environment. Try the resulting app. Keep the actual
first action, missing prerequisites and observed result in the version 2
guidance record under `firstUse`. Store public aliases for distinct sessions.
Bind the exact clipboard and `aim_guidance.first_request_digest` of the
tested markup. With a generated list using standard controls, pass its
`index.html` path as a second argument to replay the two-task check on
desktop and touch widths. Otherwise try the equivalent actual controls.
Repeat after changing this journey or its copy behavior.
Keep the 5.0.0 counterexample in `tests/fixtures/first_use` unchanged.

## GitHub Release Workflow

`.github/workflows/release.yml` publishes versioned release assets from an
existing `v*` tag. It must depend on the reusable release-readiness workflow
before packaging or uploading assets.

Tags containing a prerelease suffix are marked as GitHub prereleases and are
not promoted to Latest, including when their assets are refreshed. The product
name in sales copy remains AIM; technical manifests retain the exact release.
Ordinary version tags are explicitly published without prerelease status and
marked as Latest, including when an existing release is refreshed.

Public evaluation metadata identifies the build actually assessed, independently
of `VERSION`. A newer source candidate never inherits that build's result.

The release workflow publishes:

- `aim-pages-<version>.tar.gz`, the validated Pages artifact
- `aim-install-<version>.sh`, the retirement notice for the former bootstrap
- `aim-release-manifest-<version>.json`, the deterministic Pages release
  manifest
- `aim-skill-<version>.sha256`, the complete portable skill tree digest
- `SHA256SUMS`, the SHA-256 checksums of the four assets above

GitHub's source archives for the tag include the skill, verifier, installer,
schemas, adapters and license metadata. Follow the
[verified installation guide](version-and-installation.md#verified-installation-from-a-pinned-release).
Use `sha256sum -c SHA256SUMS` on downloaded assets with a separately trusted
copy of the checksum list.

## Pages Artifact

`scripts/validate_publication.py --output <directory>` assembles the exact
release-facing Pages tree.

It includes:

- `VERSION`
- `install/aim-install-manifest.yaml`
- `index.html`
- `install.sh`
- `robots.txt`
- `sitemap.xml`
- `AIM_OG.png`
- `github-pages/assets/`
  - the lightweight Portfolio Auto poster and silent MP4 demonstration
- all published JSON Schemas under `schemas/`, including runtime-state schema
  version `1.0`
- `LICENSE`
- documentation attribution at `licenses/LICENSE-DOCS`
- `.nojekyll`
- deterministic `release-manifest.json`

The release manifest records the AIM product release from `VERSION`, the stable
runtime contract version, runtime-state schema version, installer manifest
version, and published schema inventory. They must not be collapsed into one
number.

The builder validates source URLs before copying and validates the assembled
artifact afterward. Pages must use this builder rather than maintaining a
separate shell copy list.

`install.sh` is a compatibility tombstone for previously published links. It
must fail closed: it may print current safe installation guidance, but it must
not download, extract, or execute remote repository code.

The public website and README expose the standard portable skill command and a
reviewable source-checkout path for adaptive setup:

```bash
npx skills add joneri/agile-iteration-method --skill agile-iteration-method
git clone --depth 1 https://github.com/joneri/agile-iteration-method.git aim-source
```

## AIM release artifact

An official AIM release requires:

- a reviewed source commit
- a `v`-family source tag pointing to that commit and matching `VERSION`
- a successful release-readiness workflow for the tagged source
- a successful release workflow that creates or updates the GitHub Release for
  the tag
- source archives containing installer, validator, schemas, adapters, docs, and
  license metadata
- the validated release-facing artifact
- published schema URLs that return the tagged structural contracts
- release notes describing compatibility, migration, and known limitations

This model defines release readiness. It does not create or push a tag by
itself.

## License Boundary

Any distribution that includes AIM documentation must include attribution and
license context.

- Pages publishes `LICENSE` and `licenses/LICENSE-DOCS`.
- The installer `full` footprint installs source and documentation license
  metadata under the AIM-owned `docs/aim/` package path.
- Smaller footprints retain inline attribution in canonical documents and
  adapter packages; they do not claim to be a full documentation distribution.

## Public Claim Boundary

Release validation does not prove every marketing sentence. It does ensure the
public surface is not outside validation:

- canonical and Open Graph origins must match
- robots and sitemap origins must match
- required public files must exist
- schema IDs must match published paths
- public artifacts must include licenses
- Pages workflow must depend on the reusable gate

Semantic product-coherence checks remain the validator's responsibility.

## Development-Only Surfaces

These are not Pages or release payloads:

- `.aim/` runtime state
- Personal hints
- maintainer-only `CONTRIBUTING.md`
- temporary build output
- local caches
- unpublished analysis and working notes

## Verification

```sh
python3 -m compileall -q scripts tests
python3 -m unittest discover -s tests -v
python3 scripts/build_public_skill.py --check
python3 scripts/validate_public_skill_cli.py --source .
python3 scripts/validate_aim_runtime.py . --release
python3 scripts/validate_publication.py --output /tmp/aim-site
python3 scripts/validate_publication.py --output /tmp/aim-site --check-only
```

All commands must pass before public publication.
