#!/usr/bin/env python3
# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_stories.py
"""PO-owned Epics, TDO-owned Stories and coherent cross-Epic delivery execution.

The caller supplies real decisions and evidence. This helper validates their
scope and persistence; it cannot authenticate the human behind an authority
record. It never changes a legacy Epic workspace or invents acceptance.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from aim_quality.files import PROJECT_CHECKS, has_project_checks, read_evidence, MAX_BYTES as EVIDENCE_MAX_BYTES
from aim_quality.review import check_review
from aim_quality import approvals, story_work
from aim_quality.deferral import active_deliveries, execution_active, is_deferred
from aim_runtime_lock import runtime_lock
from aim_validator.schema_subset import validate as schema_validate

FILE = ".aim/product-backlog.json"
MAX_PRODUCT_BACKLOG_BYTES = None  # Retained local history has no project-size quota.
MAX_REQUEST_BYTES = 1_000_000
COLUMNS = (("backlog", "Backlog"), ("in_progress", "In Progress"),
           ("review", "Review"), ("done", "Done"))
PHASES = {"planned", "in_progress", "review", "validation", "acceptance", "accepted", "cancelled", "completed", "blocked"}
COMMANDS = ("move", "finish", "import", "refine", "plan", "approve", "review", "validate", "acceptance",
            "accept", "accept-revision", "accept-recheck", "measure", "rework", "cancel", "replace", "block", "unblock", "close-epic", "activity", "orchestrate", "reconcile", "relocate-bindings", "repair-review", "model-budget", "execution-focus", "core-checkpoint", "core-review", "expand-core", "continue")


class StoryError(ValueError):
    """A requirements or delivery operation could not be applied safely."""


def validate_quality_plan(plan, goals, stories, *, require_current_contract=False,
                          repo=None, execution_plan=None, cache=None):
    """New plans discover project obligations. History uses only the frozen scope."""
    from aim_quality.delivery import validate_plan
    try:
        if require_current_contract and isinstance(plan, dict):
            require("projectChecks" not in plan, "projectChecks is derived by AIM at planning.")
            root = Path(repo) if repo is not None else Path.cwd()
            if has_project_checks(root):
                from aim_quality.project_checks import select, write_paths
                before = _evidence_stamp(root, PROJECT_CHECKS)
                payload = read_evidence(root, PROJECT_CHECKS)
                if cache is not None:
                    cache[PROJECT_CHECKS] = (before, hashlib.sha256(payload).hexdigest())
                plan = dict(plan, projectChecks=select(payload, write_paths(execution_plan)))
            else:
                require("projectExclusions" not in plan, "No declared checks for project exclusions.")
        validate_plan(plan, goals, stories, require_current_contract=require_current_contract,
                      execution_plan=execution_plan)
        return plan.get("projectChecks")
    except (ValueError, OSError) as exc:
        raise StoryError(str(exc)) from exc


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def require(condition, message):
    if not condition:
        raise StoryError(message)


def text(value, label, maximum=2000):
    require(isinstance(value, str) and bool(value.strip()) and len(value) <= maximum,
            f"{label} must be non-empty text of at most {maximum} characters.")
    return value


def fields(value, required, optional=()):
    require(isinstance(value, dict), "Expected an object.")
    require(set(required) <= set(value), "Missing fields: " + ", ".join(sorted(set(required) - set(value))))
    require(set(value) <= set(required) | set(optional),
            "Unsupported fields: " + ", ".join(sorted(set(value) - set(required) - set(optional))))


def identity(value, prefix):
    require(isinstance(value, str) and len(value) <= 100
            and re.fullmatch(prefix + r"-[A-Z0-9]+(?:-[A-Z0-9]+)*", value) is not None,
            f"Expected a bounded {prefix}-* identifier.")
    return value


def unique(items, label):
    require(len(items) == len(set(items)), f"Duplicate {label}.")


def criteria(value):
    require(isinstance(value, list) and 1 <= len(value),
            "Acceptance criteria must contain one or more items.")
    for item in value:
        fields(item, ("id", "text"))
        identity(item["id"], "AC")
        text(item["text"], "Criterion")
    unique([item["id"] for item in value], "criterion IDs")


def _schema():
    root = Path(__file__).resolve().parents[1]
    for relative in ("schemas/aim-product-backlog.schema.json", "references/schemas/aim-product-backlog.schema.json"):
        path = root / relative
        if path.is_file():
            return json.loads(path.read_text())
    raise StoryError("Trusted product backlog schema is unavailable.")


def _empty():
    return {"productBacklogVersion": "1.0", "revision": 0, "updatedAt": "initial",
            "intents": [], "epics": [], "stories": [], "deliveries": []}


def validate_story_dependencies(stories, observation=False):
    """Explicit Story links and external inputs; neither creates a readiness decision."""
    by_id = {s['id']: s for s in stories}
    from graphlib import TopologicalSorter, CycleError
    for sid, story in by_id.items():
        from aim_story_links import validate_shape
        validate_shape(story)
        deps = story.get('dependsOn', [])
        require(isinstance(deps, list) and all(isinstance(i, str) for i in deps)
                and len(set(deps)) == len(deps), "Invalid Story dependency list.")
        require(all(dep in by_id for dep in deps), "Unknown or cyclic Story dependency.")
        inputs = story.get('prerequisites', [])
        require(isinstance(inputs, list), "Invalid external prerequisites.")
        for item in inputs:
            fields(item, ('id', 'text', 'resolved'), ('blocking', 'kind'))
            require(item.get('kind', 'input') in {'input', 'owner_assessment'}, 'Invalid prerequisite kind.')
            text(item['id'], 'Prerequisite identity', 100); text(item['text'], 'Prerequisite', 4000)
            require(type(item['resolved']) is bool and type(item.get('blocking', True)) is bool, "Invalid prerequisite state.")
        require(len({i['id'] for i in inputs}) == len(inputs), "Duplicate prerequisite.")
        if story.get('status', story.get('boardStatus')) == 'ready':
            require(all(by_id[d].get('status', by_id[d].get('boardStatus')) == 'done' for d in deps)
                    and all(i['resolved'] or i.get('kind') == 'owner_assessment' or not i.get('blocking', True) for i in inputs), "Ready Story has unresolved prerequisites.")
    try:
        tuple(TopologicalSorter({sid: story.get('dependsOn', []) for sid, story in by_id.items()}).static_order())
    except CycleError as exc:
        raise StoryError("Unknown or cyclic Story dependency.") from exc


def _story_snapshot(story):
    return {key: copy.deepcopy(story[key]) for key in
            ("id", "epicId", "title", "persona", "need", "benefit", "acceptanceCriteria", "revision", "dependsOn", "prerequisites", "corrects") if key in story}


def _epic_snapshot(epic):
    return {key: copy.deepcopy(epic[key]) for key in
            ("id", "intentId", "title", "outcome", "outcomeClass", "nonGoals", "acceptanceCriteria", "revision")}


def _intent_snapshot(intent):
    return {key: copy.deepcopy(intent[key]) for key in ("id", "statement", "revision")}


def _scope(delivery):
    result = {key: delivery[key] for key in ("id", "title", "goal", "stories", "epics", "intents", "planEvidence")}
    for key in ("qualityGoals", "qualityPlan", "executionPlan", "deliveryPolicy", "requestContext", "workflow", "planApprovalRequested"):
        if key in delivery:
            result[key] = delivery[key]
    return result


def _acceptance_scope(delivery):
    result = {key: delivery[key] for key in
              ("scopeSha256", "approval", "productBindings", "reviewEvidence", "validationEvidence", "criterionEvidence")}
    if "qualityMeasurements" in delivery:
        result["qualityMeasurements"] = delivery["qualityMeasurements"]
    for key in ("coreVerification", "coreVerificationHistory", "correctionContextSha256", "howToTest"):
        if key in delivery:
            result[key] = delivery[key]
    return result


def _by_id(document, collection, identifier):
    matches = [item for item in document[collection] if item["id"] == identifier]
    require(len(matches) == 1, f"Unknown {collection} identity: {identifier}.")
    return matches[0]


RAW_OBSERVATION_CACHE_BYTES = 4 * EVIDENCE_MAX_BYTES


class _EvidenceCache(dict):
    """Invocation-local hashes; retain only active quality/review payloads."""
    def __init__(self, retained_paths, context_paths=(), measurement_paths=()):
        super().__init__()
        self.retained_paths = set(retained_paths)
        self.payloads = {}
        self.context_paths = set(context_paths)
        self.quality_contexts = {}
        self.measurement_paths = set(measurement_paths)
        self.measurement_references = dict(measurement_paths) if isinstance(measurement_paths, dict) else {}
        self.raw_references = {}
        self.raw_paths = set()
        self.owner_decisions = {}
        self.revision_sources = None
        self.revision_commit = None


def _coverage_paths(request):
    """Paths whose explicit quality context a criterion consumer must honor."""
    paths = set()
    if not isinstance(request, dict):
        return paths
    ref = request.get("criteriaFrom")
    if isinstance(ref, dict) and isinstance(ref.get("path"), str):
        paths.add(ref["path"])
    criteria = request.get("criteria", [])
    for criterion in criteria if isinstance(criteria, list) else []:
        refs = criterion.get("evidence", []) if isinstance(criterion, dict) else []
        for ref in refs if isinstance(refs, list) else []:
            if isinstance(ref, dict) and isinstance(ref.get("path"), str):
                paths.add(ref["path"])
    return paths


def _remember_quality_context(cache, path, payload):
    from aim_quality.goals import _sha
    if cache is None or path not in cache.context_paths:
        return
    duplicate = False
    def pairs(items):
        nonlocal duplicate
        result = {}
        for key, value in items:
            duplicate = duplicate or key in result
            result[key] = value
        return result
    try:
        report = json.loads(payload, object_pairs_hook=pairs)
    except (ValueError, UnicodeError, RecursionError):
        return  # Opaque pre-existing logs and other evidence remain supported.
    if not isinstance(report, dict) or "context" not in report or not (
            "qualityMeasurementVersion" in report or "qualityCheckVersion" in report):
        return
    try:
        require(not duplicate, "Duplicate JSON keys in scoped quality evidence.")
        context = report["context"]
        fields(context, ("scopeSha256", "productBindingsSha256"))
        _sha(context["scopeSha256"], "Quality evidence scope")
        _sha(context["productBindingsSha256"], "Quality evidence source binding")
        cache.quality_contexts[path] = dict(context)
    except ValueError as exc:
        cache.quality_contexts[path] = {"error": str(exc)}


def _require_coverage_context(cache, reference, scope_sha256, binding_sha256):
    context = cache.quality_contexts.get(reference["path"])
    if context is None:
        return
    require("error" not in context, "Invalid scoped quality evidence: " + context.get("error", ""))
    require(scope_sha256 is not None and binding_sha256 is not None,
            "Delivery-scoped quality evidence cannot establish broader Epic coverage.")
    require(context["scopeSha256"] == scope_sha256,
            "Criterion quality evidence refers to another approved scope.")
    require(context["productBindingsSha256"] == binding_sha256,
            "Criterion quality evidence does not bind the reviewed product sources.")


def _verification_cache(document, request=None, *, command=None):
    retained = {ref["path"] for delivery in document.get("deliveries", [])
                if delivery["status"] not in {"accepted", "cancelled", "completed"}
                for record in (delivery, delivery.get("coreVerification", {}))
                for ref in record.get("qualityMeasurements", [])}
    for delivery in document.get("deliveries", []):
        if delivery['status'] not in {'accepted','cancelled', 'completed'}:
            corrected = {(c['activityId'],c['attempt']):c for c in delivery.get('reviewProofCorrections', [])}
            for correction in corrected.values():
                retained.add(correction['handoff']['path'])
            tasks = {a['id']:a for a in delivery.get('executionPlan',{}).get('activities',[])}
            latest = {r['activityId']:r for r in delivery.get('activityReceipts',[])}
            for identifier, receipt in latest.items():
                if (tasks[identifier]['kind']=='review' or (tasks[identifier]['kind']=='read' and tasks[identifier]['role']=='reviewer')) and receipt.get('evidence'):
                    retained.add(receipt['evidence'][0]['path'])
        if (delivery["status"] not in {"accepted", "cancelled", "completed"}
                and "reviewPolicy" in delivery.get("qualityPlan", {})):
            refs = delivery.get("reviewEvidence", [])
            if refs:
                retained.add(refs[0]["path"])
            if command == "validate" and isinstance(request, dict) and request.get("deliveryId") == delivery["id"]:
                refs = request.get("evidence", [])
                if isinstance(refs, list) and refs and isinstance(refs[0], dict) and isinstance(refs[0].get("path"), str):
                    retained.add(refs[0]["path"])
    if isinstance(request, dict):
        if command == 'activity' and request.get('evidence'):
            retained.add(request['evidence'][0]['path'])
        if isinstance(request.get('handoff'), dict) and isinstance(request['handoff'].get('path'), str):
            retained.add(request['handoff']['path'])
    consumer = request.get("acceptance", request) if command == "validate" and isinstance(request, dict) else request
    if isinstance(consumer, dict):
        values = consumer.get("qualityMeasurements", [])
        if isinstance(values, list):
            retained.update(ref["path"] for ref in values if isinstance(ref, dict)
                            and isinstance(ref.get("path"), str))
        ref = consumer.get("criteriaFrom")
        if isinstance(ref, dict) and isinstance(ref.get("path"), str):
            retained.add(ref["path"])
    measurements = {ref["path"]: ref for delivery in document.get("deliveries", [])
                    for record in (delivery, delivery.get("coreVerification", {}),
                                   *delivery.get("coreVerificationHistory", []), *delivery.get("reworkHistory", []))
                    for ref in record.get("qualityMeasurements", [])}
    if isinstance(consumer, dict):
        measurements.update({ref["path"]: ref for ref in consumer.get("qualityMeasurements", [])
                             if isinstance(ref, dict) and isinstance(ref.get("path"), str)})
    return _EvidenceCache(retained, _coverage_paths(consumer), measurements)


def _finish_verification(repo, cache):
    for path, (before, _) in cache.items():
        try:
            require(before == _evidence_stamp(repo, path, allow_missing=cache[path][1] is None), f"Evidence changed during verification: {path}.")
        except OSError as exc:
            raise StoryError(f"Evidence changed during verification: {path}: {exc}") from exc


def _evidence_stamp(repo, relative, *, allow_missing=False):
    """Check every component, retaining identity and regular-file change stamps.

    This is invocation-local freshness detection, never a persistent trust cache.
    The content read still uses the descriptor-based contained-file reader.
    """
    path = Path(relative)
    require(not path.is_absolute() and ".." not in path.parts and bool(path.parts),
            "Evidence path must be relative and contained.")
    current = Path(repo).resolve()
    stamps = []
    for i, component in enumerate(path.parts):
        current = current / component
        try:
            metadata = current.lstat()
        except FileNotFoundError:
            if allow_missing:
                return tuple(stamps) + (("missing", component),)
            raise
        require(not stat.S_ISLNK(metadata.st_mode)
                and not getattr(metadata, "st_file_attributes", 0) & 1024,
                "Evidence traverses a link or reparse point.")
        final = i == len(path.parts) - 1
        require(stat.S_ISREG(metadata.st_mode) if final else stat.S_ISDIR(metadata.st_mode),
                "Evidence requires regular files and directory ancestors.")
        stamp = (metadata.st_dev, metadata.st_ino, metadata.st_mode)
        if final:
            stamp += (metadata.st_size, metadata.st_mtime_ns, metadata.st_ctime_ns)
        stamps.append(stamp)
    return tuple(stamps)


def _ref(repo, reference, *, product=False, cache=None):
    fields(reference, ("path", "sha256"))
    path = text(reference["path"], "Evidence path", 1000)
    require(Path(path).as_posix() == path, "Evidence paths must use canonical relative spelling.")
    require((product or path.startswith(".aim/")) and path != FILE and "\\" not in path,
            "Evidence must be an independent artifact inside .aim.")
    require(isinstance(reference["sha256"], str)
            and re.fullmatch(r"[0-9a-f]{64}", reference["sha256"]) is not None,
            "Evidence requires a SHA-256 fingerprint.")
    if product and cache is not None and cache.revision_sources is not None and not path.startswith('.aim/'):
        if path not in cache.revision_sources:
            _orchestration_checkpoint(repo, [reference], cache.revision_commit, regular_files=True)
            cache.revision_sources[path] = reference['sha256']
        require(cache.revision_sources.get(path) == reference['sha256'],
                f'Unverified or changed Git source: {path}.')
        return copy.deepcopy(reference)
    # All cached paths are checked again at the end of this verification.
    # Repeating path traversal for each criterion defeats the bounded read set.
    if cache is not None and path in cache:
        require(cache[path][1] == reference["sha256"], f"Evidence changed: {path}.")
        return copy.deepcopy(reference)
    try:
        ledger = Path(repo) / FILE
        require(not ledger.exists() or not ledger.samefile(Path(repo) / path),
                "Evidence must be independent of the product backlog file identity.")
        before = _evidence_stamp(repo, path)
        payload = read_evidence(repo, path, EVIDENCE_MAX_BYTES)
        require(before == _evidence_stamp(repo, path), f"Evidence changed while reading: {path}.")
        actual_hash = hashlib.sha256(payload).hexdigest()
        if cache is not None:
            _remember_quality_context(cache, path, payload)
            cache[path] = (before, actual_hash)
            if path in cache.measurement_paths:
                try:
                    report = json.loads(payload)
                except (ValueError, UnicodeError):
                    report = None  # Historical non-check evidence stays opaque.
                refs = []
                if isinstance(report, dict) and report.get("qualityCheckVersion") == "1.0":
                    items = report.get("checks", [])
                    require(isinstance(items, list), "Invalid raw observation check list.")
                    refs = [item["raw"] for item in items if isinstance(item, dict) and "raw" in item]
                    for raw in refs:
                        fields(raw, ("path", "sha256"))
                        text(raw["path"], "Raw observation evidence path", 1000)
                    if path in cache.retained_paths:
                        for raw in refs:
                            cache.retained_paths.add(raw["path"])
                            cache.raw_paths.add(raw["path"])
                cache.raw_references[path] = refs
            if path in cache.retained_paths:
                require(sum(len(v) for p, v in cache.payloads.items() if p in cache.raw_paths)
                        + (len(payload) if path in cache.raw_paths else 0) <= RAW_OBSERVATION_CACHE_BYTES,
                        "Raw observation cache exceeds its bounded memory budget.")
                cache.payloads[path] = payload
    except (OSError, ValueError) as exc:
        raise StoryError(f"Cannot safely read evidence {path}: {exc}") from exc
    require(actual_hash == reference["sha256"],
            f"Evidence changed: {path}.")
    return copy.deepcopy(reference)


def _refs(repo, values, *, product=False, cache=None):
    require(isinstance(values, list) and 1 <= len(values),
            "Supply one or more source or evidence references.")
    result = [_ref(repo, value, product=product, cache=cache) for value in values]
    unique([item["path"] for item in result], "evidence paths")
    return result


def _owner_authority(value, delivery, operation):
    from aim_quality.delivery_policy import validate_authority_binding
    try:
        validate_authority_binding(value, delivery.get("deliveryPolicy") if delivery else None, operation)
    except ValueError as exc:
        prefix = "Delivery has no matching user acceptance or delegated owner decision: " if operation == "accept" else ""
        raise StoryError(prefix + str(exc)) from exc


def _authority(repo, value, scope, *, cache=None, delivery=None, operation=None):
    fields(value, ("kind", "path", "sha256", "scopeSha256"), ("id", "session"))
    _owner_authority(value, delivery, operation)
    require(value["scopeSha256"] == scope, "Authority refers to a stale or different scope.")
    _ref(repo, {key: value[key] for key in ("path", "sha256")}, cache=cache)
    if value["kind"] == "agent":
        _owner_decision_evidence(repo, value, delivery, operation, cache=cache)
    return copy.deepcopy(value)


def _checkpoint_git(repo, *args, stdin=None):
    import subprocess
    try:
        result = subprocess.run(['git', '--no-replace-objects', '-C', str(repo), *args],
                                env=dict(os.environ, GIT_NO_LAZY_FETCH='1'), input=stdin, capture_output=True, timeout=10)
    except subprocess.TimeoutExpired as exc:
        raise StoryError('Source checkpoint Git operation timed out; the ledger was not changed.') from exc
    require(result.returncode == 0, 'Source checkpoint Git commit or selected blob is unavailable.')
    return result.stdout


def _verify_git_history(repo, checkpoints):
    """Check all historical bindings in one pass, without retaining source bytes between reads."""
    if not checkpoints:
        return
    commits = set()
    sources = []
    for refs, commit in checkpoints:
        require(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', commit),
                'sourceCommit must be an exact existing Git commit SHA.')
        commits.add(commit.encode('ascii'))
        for ref in refs:
            path = os.fsencode(ref['path'])
            # Keep unusual filenames out of Git's line-oriented batch protocol.
            if b'\n' in path or b'\r' in path:
                _orchestration_checkpoint(repo, [ref], commit)
                continue
            require(b'\0' not in path, 'Invalid source checkpoint path.')
            sources.append((commit.encode('ascii') + b':' + path, ref['sha256']))

    # Resolve paths and check sizes before requesting any contents. Read by
    # exact object ID so a second path lookup cannot change the size bound.
    names = sorted(commits) + [name for name, _ in sources]
    rows = _checkpoint_git(repo, 'cat-file', '--batch-check', stdin=b'\n'.join(names) + b'\n').splitlines()
    unavailable = 'Source checkpoint Git commit or selected blob is unavailable.'
    require(len(rows) == len(names), unavailable)
    for name, row in zip(names, rows[:len(commits)]):
        require(row.startswith(name + b' commit '), 'Source checkpoint must identify the exact commit.')

    blobs = {}
    mismatch = 'Source checkpoint Git bytes differ from the declared baseline.'
    for (_, expected), row in zip(sources, rows[len(commits):]):
        match = re.fullmatch(rb'([0-9a-f]{40}|[0-9a-f]{64}) blob ([0-9]+)', row)
        require(match, unavailable)
        oid, size = match[1], int(match[2])
        require(size <= EVIDENCE_MAX_BYTES, 'Source checkpoint Git blob exceeds the product-source evidence size limit.')
        require(blobs.setdefault(oid, (size, expected)) == (size, expected), mismatch)

    def verify_batch(batch):
        data = _checkpoint_git(repo, 'cat-file', '--batch', stdin=b'\n'.join(batch) + b'\n')
        offset = 0
        for oid in batch:
            size, expected = blobs[oid]
            header = oid + b' blob ' + str(size).encode('ascii') + b'\n'
            require(data.startswith(header, offset), unavailable)
            offset += len(header)
            end = offset + size
            require(data[end:end+1] == b'\n', unavailable)
            require(hashlib.sha256(memoryview(data)[offset:end]).hexdigest() == expected, mismatch)
            offset = end + 1
        require(offset == len(data), unavailable)

    batch, total = [], 0
    for oid, (size, _) in blobs.items():
        if total + size > 8 * EVIDENCE_MAX_BYTES or len(batch) == 512:
            verify_batch(batch)
            batch, total = [], 0
        batch.append(oid)
        total += size
    if batch:
        verify_batch(batch)


def _revision_entry(repo, commit, relative):
    path = Path(relative)
    require(path.parts and not path.is_absolute() and '..' not in path.parts and
            path.parts[0] != '.aim' and path.as_posix() == relative and '\\' not in relative,
            'Use a contained product path in the reviewed Git commit.')
    entry = _checkpoint_git(repo, '--literal-pathspecs', 'ls-tree', '-z', commit, '--', relative)
    if not entry:
        return None
    mode, _, name = entry.partition(b'\t')
    require(name == os.fsencode(relative) + b'\0', 'Ambiguous Git path.')
    return mode


def _revision_absent(repo, commit, path):
    parts = Path(path).parts
    for i in range(1, len(parts)):
        entry = _revision_entry(repo, commit, '/'.join(parts[:i]))
        if entry is None:
            return True
        require(entry.startswith(b'040000 tree '), 'Unsafe Git ancestor.')
    return _revision_entry(repo, commit, path) is None


def _orchestration_checkpoint(repo, sources, source_commit=None, *, regular_files=False):
    """Retain only explicit scoped source bytes; no workspace backup or execution."""
    import base64
    if source_commit is not None:
        require(isinstance(source_commit, str) and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', source_commit), 'sourceCommit must be an exact existing Git commit SHA.')
        def git(*args):
            return _checkpoint_git(repo, *args)
        resolved = git('rev-parse', '--verify', source_commit + '^{commit}').decode().strip()
        require(resolved == source_commit, 'Source checkpoint must identify the exact commit.')
        for ref in sources:
            if regular_files:
                mode = _revision_entry(repo, source_commit, ref['path'])
                require(mode and mode.startswith((b'100644 blob ', b'100755 blob ')),
                        'Reviewed Git source must be an existing regular file.')
            object_id = source_commit + ':' + ref['path']
            try:
                size = int(git('cat-file', '-s', object_id).decode('ascii').strip())
            except (ValueError, UnicodeError) as exc:
                raise StoryError('Source checkpoint Git blob size is invalid.') from exc
            require(0 <= size <= EVIDENCE_MAX_BYTES,
                    'Source checkpoint Git blob exceeds the product-source evidence size limit.')
            payload = git('cat-file', 'blob', object_id)
            require(len(payload) == size, 'Source checkpoint Git blob changed while reading.')
            require(hashlib.sha256(payload).hexdigest() == ref['sha256'], 'Source checkpoint Git bytes differ from the declared baseline.')
        return dict(kind='git', commit=source_commit, files=copy.deepcopy(sources))
    files = []
    total = 0
    for ref in sources:
        payload = read_evidence(repo, ref['path'])
        require(hashlib.sha256(payload).hexdigest() == ref['sha256'], 'Source changed during baseline checkpoint.')
        total += len(payload)
        require(total <= 262144, 'Inline usable baseline checkpoint is limited to 256 KiB of explicitly named sources; narrow the scope or retain a version externally before activating it.')
        files.append(dict(path=ref['path'], sha256=ref['sha256'], contentBase64=base64.b64encode(payload).decode('ascii')))
    return dict(kind='inline', files=files)


def _orchestration_authority(repo, authority, request, delivery, *, cache=None):
    if authority.get('kind') == 'agent':
        fields(authority, ('kind', 'path', 'sha256', 'scopeSha256', 'id', 'session'))
        _owner_authority(authority, delivery, 'orchestrate')
        require(authority['scopeSha256'] == delivery['scopeSha256'], 'Authority refers to a stale or different scope.')
        _ref(repo, delivery['deliveryPolicy']['owner']['mandate'], cache=cache)
        _ref(repo, {k: authority[k] for k in ('path', 'sha256')}, cache=cache)
        value = copy.deepcopy(authority)
    else:
        value = _authority(repo, authority, delivery['scopeSha256'], cache=cache)
    payload = read_evidence(repo, value['path'], 16384)
    require(hashlib.sha256(payload).hexdigest() == value['sha256'], 'Owner decision changed while reading.')
    try:
        decision = json.loads(payload)
    except (ValueError, UnicodeError) as exc:
        raise StoryError('Owner orchestration decision must be a scoped JSON record.') from exc
    expected = dict(orchestrationDecisionVersion=1, operation='orchestration_decision',
                    scopeSha256=delivery['scopeSha256'])
    for key in ('outcomeId', 'contextSha256', 'decision', 'actionKey', 'coordinatorSession'):
        expected[key] = request[key]
    for key in ('priority', 'targetOutcomeId', 'additionalAttempts'):
        if key in request:
            expected[key] = request[key]
    if value['kind'] == 'agent':
        expected.update(id=value['id'], session=value['session'])
    require(decision == expected, 'Owner decision must bind this exact campaign context, changed action, priority and coordinator.')
    return value


def _owner_decision_evidence(repo, value, delivery, operation, *, cache=None):
    from aim_quality.delivery_policy import parse_owner_decision, validate_owner_decision
    decisions = cache.owner_decisions if cache is not None else {}
    key = (value["path"], value["sha256"])
    try:
        if key not in decisions:
            payload = read_evidence(repo, value["path"], 16384)
            require(hashlib.sha256(payload).hexdigest() == value["sha256"],
                    "Owner decision evidence changed while reading.")
            decisions[key] = parse_owner_decision(payload)
        validate_owner_decision(decisions[key], value, delivery["id"], operation)
    except ValueError as exc:
        raise StoryError(str(exc)) from exc


def _criterion_evidence(repo, values, expected, *, stories, cache=None,
                        scope_sha256=None, binding_sha256=None):
    require(isinstance(values, list) and len(values) == len(expected),
            "Evidence must cover every selected acceptance criterion exactly once.")
    if cache is None:
        cache = _EvidenceCache([], _coverage_paths({"criteria": values}))
    result = []
    actual = []
    for value in values:
        fields(value, ("storyId", "criterionId", "evidence") if stories else ("criterionId", "evidence"))
        key = (value["storyId"], value["criterionId"]) if stories else value["criterionId"]
        actual.append(key)
        refs = _refs(repo, value["evidence"], cache=cache)
        for ref in refs:
            _require_coverage_context(cache, ref, scope_sha256, binding_sha256)
        result.append({**value, "evidence": refs})
    unique(actual, "criterion evidence")
    require(set(actual) == set(expected), "Criterion evidence does not match the approved requirements.")
    return result


def _one_input(request, first, second):
    require((first in request) != (second in request),
            f"Supply exactly one of {first} or {second}.")


def _source_bindings(repo, paths, *, cache=None):
    """Freeze explicitly selected current sources at entry to review."""
    require(isinstance(paths, list) and 1 <= len(paths), "Supply one or more source paths.")
    for path in paths:
        text(path, "Source path", 1000)
    unique(paths, "source paths")
    bindings = []
    for path in paths:
        try:
            before = _evidence_stamp(repo, path)
            # Cache entries must satisfy the same independence check as _ref.
            # Otherwise a backlog hard link could seed an apparently valid ref.
            ledger = Path(repo) / FILE
            require(not ledger.exists() or not ledger.samefile(Path(repo) / path),
                    "Evidence must be independent of the product backlog file identity.")
            if cache is not None and path in cache:
                require(before == cache[path][0], f"Source changed while binding: {path}.")
                fingerprint = cache[path][1]
            else:
                payload = read_evidence(repo, path, EVIDENCE_MAX_BYTES)
                fingerprint = hashlib.sha256(payload).hexdigest()
                if cache is not None:
                    _remember_quality_context(cache, path, payload)
                    cache[path] = (before, fingerprint)
                    if path in cache.retained_paths:
                        cache.payloads[path] = payload
            require(before == _evidence_stamp(repo, path), f"Source changed while reading: {path}.")
        except (OSError, ValueError) as exc:
            raise StoryError(f"Cannot safely bind source {path}: {exc}") from exc
        bindings.append({"path": path, "sha256": fingerprint})
    return _refs(repo, bindings, product=True, cache=cache)


def _coverage_evidence(repo, request, expected, *, stories, epic_id=None, cache=None,
                       scope_sha256=None, binding_sha256=None):
    """Expand an explicit coverage declaration; never infer proof from test counts.

    Only request syntax changes. Persist the same criterion/reference records as
    the full input form, with the report's supplied hash (never a refreshed hash).
    """
    _one_input(request, "criteria", "criteriaFrom")
    if cache is None:
        paths = _coverage_paths(request)
        cache = _EvidenceCache(paths if "criteriaFrom" in request else [], paths)
    if "criteria" in request:
        return _criterion_evidence(repo, request["criteria"], expected, stories=stories, cache=cache,
                                   scope_sha256=scope_sha256, binding_sha256=binding_sha256)
    reference = request["criteriaFrom"]
    require(isinstance(reference, dict), "Criterion coverage requires an evidence reference.")
    text(reference.get("path"), "Criterion coverage path", 1000)
    ref = _ref(repo, reference, cache=cache)
    _require_coverage_context(cache, ref, scope_sha256, binding_sha256)
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate key in criterion coverage JSON.")
            result[key] = value
        return result
    try:
        report = json.loads(cache.payloads[ref["path"]], object_pairs_hook=unique_object)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise StoryError(f"Invalid criterion coverage JSON: {exc}") from exc
    require(isinstance(report, dict), "Criterion coverage report must be an object.")
    if stories:
        coverage = report.get("criterionCoverage")
        selected = {story_id for story_id, _ in expected}
        require(isinstance(coverage, dict) and set(coverage) == selected,
                "Criterion coverage must match the selected Stories exactly.")
        for story_id in selected:
            actual = coverage[story_id]
            wanted = {criterion_id for sid, criterion_id in expected if sid == story_id}
            require(isinstance(actual, dict) and set(actual) == wanted,
                    "Criterion coverage must match every selected criterion exactly.")
        records = []
        for story_id, criterion_id in expected:
            text(coverage[story_id][criterion_id], "Criterion coverage assessment", 4000)
            records.append({"storyId": story_id, "criterionId": criterion_id, "evidence": [copy.deepcopy(ref)]})
        return records
    epics = report.get("epicCoverage")
    require(isinstance(epics, dict) and epic_id in epics,
            "Epic coverage must explicitly identify the requested Epic.")
    coverage = epics[epic_id]
    require(isinstance(coverage, dict) and set(coverage) == set(expected),
            "Epic coverage must match every Epic criterion exactly.")
    for criterion_id in expected:
        text(coverage[criterion_id], "Criterion coverage assessment", 4000)
    return [{"criterionId": criterion_id, "evidence": [copy.deepcopy(ref)]} for criterion_id in expected]


def project_graph(*args, **kwargs):
    # Historical callers import this entry point from aim_stories.
    from aim_quality.graph import project_graph as project
    return project(*args, **kwargs)


def validate_document(document):
    """Validate structure and relationships; no repository reads or writes."""
    from aim_quality.delivery_policy import normalize_policy
    from aim_quality.goals import validate_goals
    from aim_quality.graph import validate_activity_receipts, validate_execution_plan, validate_parallel_work
    issues = schema_validate(document, _schema())
    require(not issues, "Invalid product backlog: " + "; ".join(str(item) for item in issues[:8]))
    require(document["revision"] >= 0, "Store revision must not be negative.")
    for collection, prefix in (("intents", "INT"), ("epics", "EPIC"), ("stories", "US"), ("deliveries", "DI")):
        unique([item["id"] for item in document[collection]], collection + " IDs")
        for item in document[collection]:
            identity(item["id"], prefix)
            if collection != "deliveries":
                require(item["revision"] >= 1, "Requirement revisions must be positive.")
    intents = {item["id"]: item for item in document["intents"]}
    epics = {item["id"]: item for item in document["epics"]}
    stories = {item["id"]: item for item in document["stories"]}
    if "backlogConnections" in document or any(link.get('provider') == 'connected'
                                             for link in document.get('backlogLinks', [])):
        from aim_byob_connected import validate_connections
        validate_connections(document)
    if "backlogLinks" in document:
        from aim_byob import validate_links
        validate_links(document["backlogLinks"], stories)
    for epic in epics.values():
        require(epic["intentId"] in intents, "Epic references an unknown Intent.")
        criteria(epic["acceptanceCriteria"])
        criteria(epic["originalAcceptanceCriteria"])
    validate_story_dependencies(list(stories.values()))
    for story in stories.values():
        require(story["priority"] >= 1, "Story priority must be positive.")
        require(story["epicId"] in epics, "Story references an unknown Epic.")
        criteria(story["acceptanceCriteria"])
        criteria(story["originalAcceptanceCriteria"])
    from aim_quality.orchestration_runtime import validate_native_document
    validate_native_document(document)
    from aim_quality.continuation import validate as validate_continuation_history
    validate_continuation_history(document)
    from aim_quality.model_budget import validate_extensions
    validate_extensions(document)
    from aim_quality.reconciliation import validate_records
    reconciled = validate_records(document)
    ownership = {}
    accepted = dict(reconciled)
    story_owners = story_work.owners(document)
    for sid, story in stories.items():
        if 'work' in story:
            require(sid not in reconciled, 'Reconciled Story is already settled.')
            story_work.validate(story, story_owners.get(sid, {}))
            if story['status'] == 'done':
                accepted[sid] = story['work']
    from aim_quality.deferral import validate as validate_deferrals
    validate_deferrals(document)
    for delivery in document["deliveries"]:
        if 'workflow' in delivery:
            workflow=delivery['workflow']
            require(set(workflow)=={'version','coreReviewRequired'} and type(workflow['version']) is int
                    and workflow['version']==1 and type(workflow['coreReviewRequired']) is bool
                    and 'requestContext' in delivery, 'Invalid frozen current workflow contract.')
            require(workflow['coreReviewRequired'] == (delivery.get('qualityPlan',{}).get('reviewPolicy',{}).get('mode')=='independent'),
                    'Current material workflow cannot omit independent early review.')
        require("bindingRelocations" not in delivery or "executionPlan" in delivery,
                "Binding relocation history requires the original execution plan.")
        require('activityReworkRevision' not in delivery or 'executionPlan' in delivery,
                'Activity rework revision requires an execution plan.')
        if "executionPlan" in delivery:
            try:
                validate_execution_plan(delivery["executionPlan"], delivery["stories"])
                validate_activity_receipts(delivery)
            except ValueError as exc:
                raise StoryError(str(exc)) from exc
        if "deliveryPolicy" in delivery:
            try:
                require(normalize_policy(delivery["deliveryPolicy"]) == delivery["deliveryPolicy"],
                        "Stored delivery policy must be normalized.")
            except ValueError as exc:
                raise StoryError(str(exc)) from exc
        from aim_quality.core_review import validate as validate_core_history
        validate_core_history(delivery)
        validate_goals(delivery.get("qualityGoals", []))
        if "qualityPlan" in delivery:
            validate_quality_plan(delivery["qualityPlan"], delivery.get("qualityGoals", []), delivery["stories"],
                                  execution_plan=delivery.get("executionPlan"))
        require(delivery["scopeSha256"] == digest(_scope(delivery)), "Delivery scope fingerprint is invalid.")
        unique([item["id"] for item in delivery["stories"]], "selected Stories")
        unique([item["id"] for item in delivery["epics"]], "selected Epics")
        unique([item["id"] for item in delivery["intents"]], "selected Intents")
        require({item["epicId"] for item in delivery["stories"]} == {item["id"] for item in delivery["epics"]},
                "Delivery Epic snapshots do not match its Stories.")
        require({item["intentId"] for item in delivery["epics"]} == {item["id"] for item in delivery["intents"]},
                "Delivery Intent snapshots do not match its Epics.")
        from aim_quality.disposition import validate_record
        validate_record(document, delivery)
        if delivery["status"] == "cancelled":
            continue
        effective = delivery.get("blockedFrom") if delivery["status"] == "blocked" else delivery["status"]
        require(effective in PHASES - {"blocked", "cancelled"}, "Invalid blocked phase.")
        for snapshot in delivery["stories"]:
            require(snapshot["id"] in stories, "Delivery references an unknown Story.")
            story = stories[snapshot["id"]]
            require(snapshot == _story_snapshot(story), "Selected Story changed after planning.")
            require(story["id"] not in reconciled, "Reconciled Story also belongs to a delivery.")
            require(story["id"] not in ownership, "A Story belongs to overlapping deliveries.")
            ownership[story["id"]] = delivery["id"]
            expected_status = "done" if effective == "accepted" else "ready" if effective == "planned" else effective
            if 'work' in story:
                require(effective != 'planned' and (effective not in {'completed','accepted'} or story['status']=='done'),
                        'Invalid Story decision for delivery phase.')
            else:
                require(effective != 'completed' and story["status"] == expected_status, "Story phase contradicts its delivery.")
            if effective == "accepted":
                accepted[story["id"]] = delivery
        for snapshot in delivery["epics"]:
            require(snapshot["id"] in epics, "Delivery references an unknown Epic.")
            if effective not in {"accepted", "completed"}:
                require(snapshot == _epic_snapshot(epics[snapshot["id"]]), "Selected Epic changed after planning.")
        for snapshot in delivery["intents"]:
            require(snapshot["id"] in intents, "Delivery references an unknown Intent.")
            if effective not in {"accepted", "completed"}:
                require(snapshot == _intent_snapshot(intents[snapshot["id"]]), "Selected Intent changed after planning.")
        if effective != "planned":
            require("approval" in delivery, "Delivery has no Gate A/B authority.")
            _owner_authority(delivery["approval"], delivery, "approve")
            require(delivery["approval"]["scopeSha256"] == delivery["scopeSha256"], "Approval scope mismatch.")
        if effective in {"validation", "acceptance", "accepted"}:
            require(bool(delivery.get("reviewEvidence")), "Delivery requires passed review evidence.")
        if effective in {"review", "validation", "acceptance", "accepted"}:
            require(bool(delivery.get("productBindings")), "Delivery requires product source bindings.")
        if effective in {"acceptance", "accepted"}:
            require(bool(delivery.get("validationEvidence")) and bool(delivery.get("criterionEvidence")),
                    "Delivery requires validation and criterion evidence.")
            expected = {(story["id"], ac["id"]) for story in delivery["stories"] for ac in story["acceptanceCriteria"]}
            actual = [(item["storyId"], item["criterionId"]) for item in delivery["criterionEvidence"]]
            require(len(actual) == len(expected) and set(actual) == expected, "Incomplete delivery criterion evidence.")
            require(not delivery.get("qualityGoals") or bool(delivery.get("qualityMeasurements"))
                    or bool(delivery.get("coreVerification")),
                    "Delivery requires measured quality goals.")
            require(delivery.get("acceptanceSha256") == digest(_acceptance_scope(delivery)), "Acceptance scope mismatch.")
        if effective == "accepted":
            _owner_authority(delivery.get("acceptance", {}), delivery, "accept")
            require(delivery.get("acceptance", {}).get("scopeSha256") == delivery["acceptanceSha256"],
                    "Delivery has no matching user acceptance.")
    try:
        validate_parallel_work(document)
    except ValueError as exc:
        raise StoryError(str(exc)) from exc
    for story in stories.values():
        if story["status"] not in {"draft", "ready"}:
            require("work" in story or story["id"] in ownership or story["id"] in reconciled, "Story lifecycle has no delivery or reconciliation evidence.")
    for epic in epics.values():
        if epic["status"] == "closed":
            require(epic.get("closure", {}).get("authority", {}).get("kind") == "user",
                    "Epic closure requires supplied user authority.")
            members = [item for item in stories.values() if item["epicId"] == epic["id"]]
            require(bool(members) and all(item["id"] in accepted for item in members), "Closed Epic has unfinished Stories.")
            require("closure" in epic, "Epic closure requires explicit evidence and authority.")
            expected = {item["id"] for item in epic["acceptanceCriteria"]}
            actual = [item["criterionId"] for item in epic["closure"]["criteria"]]
            require(len(actual) == len(expected) and set(actual) == expected, "Incomplete Epic closure evidence.")
            require(epic["closure"]["authority"]["scopeSha256"] == digest(_closure_scope(document, epic, epic["closure"]["criteria"])),
                    "Epic closure scope mismatch.")


def _quality_refs(repo, values, *, cache):
    refs = _refs(repo, values, cache=cache)
    # Preserve the direct raw bytes of failed, reworked and accepted observations.
    # Do not reassess historical product sources or recursively follow raw data.
    for ref in refs:
        for raw in cache.raw_references.get(ref["path"], []):
            _ref(repo, raw, cache=cache)
    return refs


def _request_source(repo, reference, *, cache=None):
    from aim_quality.source_request import read_record
    _ref(repo,reference,cache=cache)
    return read_record(repo,reference)


def verify_evidence(repo, document, *, cache=None, live_id=None):
    """Verify ledger proof globally, and current checkout readiness for the selected scope.

    Unscoped reads still audit the entire checkout. A sibling in need of
    rework cannot veto this delivery or supply any of its acceptance proof.
    """
    from aim_quality.graph import validate_parallel_work
    validate_parallel_work(document, repo=repo)
    # Retain only active quality/review JSON. Historical references and product
    # files retain hashes/stamps, not their content bytes.
    if cache is None:
        cache = _verification_cache(document)
    else:
        discovered = _verification_cache(document)
        cache.retained_paths.update(discovered.retained_paths)
        cache.measurement_paths.update(discovered.measurement_paths)
        cache.measurement_references.update(discovered.measurement_references)
    # Discover all active consumers before history can read the same raw file.
    # This retains only active raw payloads, with hashes/stamps for all history.
    for path in sorted(cache.measurement_paths & cache.retained_paths):
        if path in cache.measurement_references:
            _ref(repo, cache.measurement_references[path], cache=cache)
    for event in document.get("deliveryDeferrals", []):
        _request_source(repo,event["context"]["originalRequest"],cache=cache)
        _ref(repo,{k:event["authority"][k] for k in ("path","sha256")},cache=cache)
    git_checkpoints = []
    for delivery in document["deliveries"]:
        if 'requestContext' in delivery:
            from aim_quality.source_request import read_context
            ref=delivery['requestContext']['sourceRequest']
            _ref(repo,ref,cache=cache)
            read_context(repo,delivery)
        if delivery["status"] == "cancelled":
            if "disposition" in delivery:
                _verify_disposition(repo, delivery["disposition"], cache=cache)
            continue
        live = execution_active(document, delivery) and live_id in (None, delivery["id"])
        for receipt in delivery.get('activityReceipts', []):
            if 'writeBaseline' in receipt:
                _ref(repo, receipt['writeBaseline'], cache=cache)
        from aim_quality.core_review import verify as verify_core_history
        verify_core_history(repo,delivery,
            bind=lambda ref:_ref(repo,ref,cache=cache),
            read_reference=lambda ref:read_evidence(repo,_ref(repo,ref,cache=cache)["path"]),
            verify_git=lambda refs,commit:git_checkpoints.append((refs, commit)))
        from aim_quality.binding_relocation import verify_records as verify_relocations
        verify_relocations(delivery, lambda ref: _ref(repo, ref, product=True, cache=cache) if live else None,
                           lambda refs: _refs(repo, refs, cache=cache))
        corrections = delivery.get('reviewProofCorrections', [])
        for correction in {(c['activityId'],c['attempt']):c for c in corrections}.values():
            _ref(repo, correction['handoff'], cache=cache)
        for correction in corrections:
            if correction['authority'] is not None:
                _ref(repo, {k: correction['authority'][k] for k in ('path','sha256')}, cache=cache)
        if is_deferred(document,delivery):
            # Keep historical proof immutable without treating its reviewed
            # product paths as today's workspace. Supported proof corrections
            # retire the old anomaly; consume only their effective references.
            from aim_quality.review_proof import effective_evidence
            latest = {r['activityId']:r for r in delivery.get('activityReceipts',[])}
            for receipt in latest.values():
                if receipt['status'] == 'completed' and receipt.get('reworkRevision',0) == delivery.get('activityReworkRevision',0):
                    _refs(repo,effective_evidence(delivery,receipt),cache=cache)
        _refs(repo, delivery["planEvidence"], cache=cache)
        owner = delivery.get("deliveryPolicy", {}).get("owner", {})
        if owner.get("kind") == "agent":
            _ref(repo, owner["mandate"], cache=cache)
        # Accepted bindings record the inspected historical product snapshot.
        # Later deliveries may legitimately change those same product files.
        if live and "productBindings" in delivery:
            _refs(repo, delivery["productBindings"], product=True, cache=cache)
        for key in ("approval", "acceptance"):
            if key in delivery:
                _ref(repo, {field: delivery[key][field] for field in ("path", "sha256")}, cache=cache)
                if delivery[key]["kind"] == "agent":
                    _owner_decision_evidence(repo, delivery[key], delivery,
                                             "approve" if key == "approval" else "accept", cache=cache)
        decision = delivery.get('acceptance', {})
        if decision.get('path', '').startswith('.aim/accepted-revision-'):
            record = json.loads(read_evidence(repo, decision['path']))
            approvals.verify_revision_record(document, delivery, record)
        if decision.get('path', '').startswith('.aim/accepted-recheck-'):
            _verify_recheck(repo, document, delivery, cache)
        for key in ("reviewEvidence", "validationEvidence"):
            if key in delivery:
                _refs(repo, delivery[key], cache=cache)
        if delivery.get("qualityMeasurements"):
            _quality_refs(repo, delivery["qualityMeasurements"], cache=cache)
        if "coreVerification" in delivery:
            _quality_refs(repo, delivery["coreVerification"]["qualityMeasurements"], cache=cache)
        for previous in delivery.get("coreVerificationHistory", []):
            _quality_refs(repo, previous["qualityMeasurements"], cache=cache)
        for previous in delivery.get("reworkHistory", []):
            if previous.get("qualityMeasurements"):
                _quality_refs(repo, previous["qualityMeasurements"], cache=cache)
        for item in delivery.get("criterionEvidence", []):
            _refs(repo, item["evidence"], cache=cache)
        effective = delivery.get("blockedFrom", delivery["status"])
        if live and effective in {"validation", "acceptance"}:
            _require_review(repo, delivery, cache=cache, document=document)
        if live and effective == "acceptance" and (delivery.get("qualityGoals") or delivery.get("qualityPlan")):
            _require_quality(repo, delivery, cache=cache)
    _verify_git_history(repo, git_checkpoints)
    from aim_quality.model_budget import validate_extensions
    validate_extensions(document, lambda ref: read_evidence(repo, _ref(repo, ref, cache=cache)['path']))
    from aim_quality.orchestration_runtime import campaigns, validate_ownership
    from aim_quality.model_pool import validate_receipts as validate_model_receipts
    for delivery in document['deliveries']:
        try:
            validate_model_receipts(delivery,
                read_reference=lambda ref: read_evidence(repo, _ref(repo, ref, cache=cache)['path']))
        except ValueError as exc:
            raise StoryError(str(exc)) from exc
    for campaign in campaigns(document):
        for record in campaign['observations'] + campaign['decisions']:
            _refs(repo, record['evidence'], cache=cache)
            if 'authority' in record:
                _ref(repo, {k: record['authority'][k] for k in ('path', 'sha256')}, cache=cache)
    for delivery in document['deliveries']:
        activations = delivery.get('orchestrationActivationHistory', []) + ([delivery['orchestrationActivation']] if 'orchestrationActivation' in delivery else [])
        previous = None
        for activation in activations:
            _refs(repo, activation['evidence'], cache=cache)
            for actor in activation['dispatchers']:
                _refs(repo, actor['evidence'], cache=cache)
            try:
                validate_ownership(delivery, activation, previous,
                    read_reference=lambda ref: read_evidence(repo, _ref(repo, ref, cache=cache)['path']))
            except ValueError as exc:
                raise StoryError(str(exc)) from exc
            previous = activation
    for epic in document["epics"]:
        if "closure" in epic:
            record = epic["closure"]
            _ref(repo, {field: record["authority"][field] for field in ("path", "sha256")}, cache=cache)
            for item in record["criteria"]:
                _refs(repo, item["evidence"], cache=cache)

    from aim_quality.reconciliation import verify_record
    for record in document.get("reconciliations", []):
        verify_record(repo, record, cache)
    _finish_verification(repo, cache)


def _require_activity_completion(repo, delivery, *, cache=None, document=None):
    if "executionPlan" not in delivery:
        return
    graph = project_graph(repo, document if document is not None else {"deliveries": [delivery]}, None,
                          delivery["id"], include_assignments=False,
                          check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache))
    require(not graph.get("unresolvedWriters") and all(a["status"] == "completed" for a in graph["activities"]),
            "Delivery has unresolved or stale execution activities; finish or rework before review. "
            "For only a terminal final-review proof change on unchanged product/prerequisites, use review-handoff then repair-review; preserve receipts and resources.")


def _require_repair_graph(repo,document,delivery,request,*,cache):
    task=next(a for a in delivery['executionPlan']['activities'] if a['id']==request['activityId'])
    if task['kind']=='review':
        return _require_activity_completion(repo,delivery,cache=cache,document=document)
    graph = project_graph(repo, document, None, delivery['id'], include_assignments=False,
                          check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache))
    descendants={task['id']}
    for _ in graph['activities']:
        descendants.update(a['id'] for a in graph['activities'] if set(a['dependsOn']) & descendants)
    for activity in graph['activities']:
        require(activity['status']=='completed' or (activity['id'] in descendants and activity['status'] in {'pending','ready','blocked'}
                and activity['session'] is None), 'Unrelated stale, failed or running work prevents proof-only recovery.')


def _require_review(repo, delivery, *, cache, document=None):
    """Consume the existing review record at the native validation boundary."""
    _require_activity_completion(repo, delivery, cache=cache, document=document)
    policy = delivery.get("qualityPlan", {}).get("reviewPolicy")
    from aim_quality.review_proof import effective_evidence, read_handoff
    tasks = {a['id']:a for a in delivery.get('executionPlan',{}).get('activities',[])}
    latest = {r['activityId']:r for r in delivery.get('activityReceipts',[])}
    def read_bound(ref):
        _ref(repo, ref, product=True, cache=cache)
        return cache.payloads.get(ref['path'])
    for identifier, receipt in latest.items():
        from aim_quality.review_proof import is_review_task
        if not is_review_task(tasks[identifier]) or receipt['status'] != 'completed':
            continue
        ref = effective_evidence(delivery, receipt)[0]
        payload = read_bound(ref)
        try:
            candidate = json.loads(payload)
        except (ValueError, UnicodeError):
            continue  # Historical pre-handoff evidence remains historical.
        if isinstance(candidate,dict) and 'handoff' in candidate:
            read_handoff(repo, delivery, receipt, ref, receipt['sourceBindings'], read_bound, eligible=True)
    if policy is None:
        return  # Preserve historical approved scope; new handoffs still retain negative verdicts.
    reference = delivery["reviewEvidence"][0]
    _ref(repo, reference, cache=cache)
    def pairs(items):
        result = {}
        for name, value in items:
            require(name not in result, "Review evidence has duplicate JSON keys.")
            result[name] = value
        return result
    def reviewed_reference(root, ref):
        try:
            _ref(root, ref, product=True, cache=cache)
        except (OSError, ValueError):
            return None, False
        return None, True
    try:
        record = json.loads(cache.payloads[reference["path"]], object_pairs_hook=pairs)
        require(isinstance(record, dict) and record.get("scopeSha256") == delivery["scopeSha256"],
                "Review evidence must bind the approved scopeSha256.")
        _require_outcome_assessment(delivery, record, repo=repo)
        assessment = check_review(repo, record, [r["path"] for r in delivery["productBindings"]],
                                  require_independent=policy["mode"] == "independent",
                                  allowed_exceptions=("trivial",) if policy["mode"] == "self" else (),
                                  read_reference=reviewed_reference,
                                  check_absent=(lambda root, path: _revision_absent(root, cache.revision_commit, path))
                                  if cache.revision_commit else None)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise StoryError(f"Invalid structured review evidence: {exc}") from exc
    require(assessment["eligible"], "Review requirements not met: " + "; ".join(assessment["diagnostics"]))



def review_requirements(delivery, repo=None, *, stage="delivery"):
    """The preserved product context, not a reconstruction from passing checks."""
    from aim_quality.review_proof import requirements
    return requirements(delivery, repo=repo, stage=stage)


def _require_outcome_assessment(delivery, record, repo=None, *, stage="delivery"):
    if delivery.get("qualityPlan", {}).get("reviewPolicy", {}).get("outcomeAssessment"):
        require("outcomeAssessment" in record,
                "Review must assess the original product outcome and decisive limitations in outcomeAssessment; passing checks alone are insufficient.")
        require(record.get("originalRequirements") == review_requirements(delivery, repo=repo, stage=stage),
                "Review must retain the frozen originalRequirements, including shared product obligations.")


def review_record(repo, request, expected_sha256=None, *, handoff=False):
    """Format supplied reviewer observations against a confirmed review snapshot.

    Read-only: bindings are copied, never refreshed. Identity and semantic review
    remain the reviewer's declarations; this helper neither performs nor accepts
    the review. Open material findings can be recorded, but still block validate.
    """
    from aim_quality.goals import _sha
    extra = ('activityId','attempt','finalized','sourcePaths') if handoff else ()
    fields(request, ("deliveryId", "reviewer", "reviewMode", "findings", *(('activityId','attempt','finalized') if handoff else ())),
           ("implementer", "implementers", "exception", "notes", "observations", "outcomeAssessment", *extra))
    _one_input(request, "implementer", "implementers")
    _sha(expected_sha256, "Confirmed review receipt")
    identity(request["deliveryId"], "DI")
    if "notes" in request:
        text(request["notes"], "Review notes", 4096)
    if "observations" in request:
        observations = request["observations"]
        require(isinstance(observations, list),
                "Review observations must be a list.")
        for observation in observations:
            text(observation, "Review observation", 4096)
    repo = Path(repo).resolve()
    before = _evidence_stamp(repo, FILE)
    document, current_hash = load(repo, check_evidence=False)
    require(current_hash == expected_sha256, "Stale review receipt; use the confirmed current review digest.")
    delivery = _by_id(document, "deliveries", request["deliveryId"])
    cache = _EvidenceCache(())
    metadata = None
    historical_sources={}
    if handoff:
        from aim_quality.review_proof import target, latest, handoff_metadata
        task, receipt = target(delivery, request['activityId'], request['attempt'])
        latest(delivery, receipt)
        require(request['finalized'] is True, 'Reviewer must explicitly finalize the handoff.')
        require(delivery.get('blockedFrom',delivery['status']) in {'in_progress','review','validation','acceptance'},
                'Finalize review only for approved active work.')
        require(receipt['status'] in {'running','completed'}, 'Finalize an actual running or previously completed review.')
        if receipt['status'] == 'running':
            require(delivery['status'] == 'in_progress' and request['reviewer']['session'] == receipt['session'],
                    'Only the actual running reviewer may finalize this handoff.')
            require('sourcePaths' in request, 'Final review must name its complete reviewed source paths.')
        if task['kind']=='read' and receipt['status']=='completed':
            from aim_quality.binding_relocation import effective_bindings
            bindings=copy.deepcopy(receipt['sourceBindings'])
            require('sourcePaths' not in request or request['sourcePaths']==[r['path'] for r in bindings],
                    'A historical recovery handoff retains the original reviewed source paths.')
            preserved=effective_bindings(delivery,receipt)
            _refs(repo,preserved,product=True,cache=cache)
            historical_sources={r['path']:(r,effective) for r,effective in zip(bindings,preserved)}
        else:
            bindings = (_source_bindings(repo,request['sourcePaths'],cache=cache) if 'sourcePaths' in request
                        else _refs(repo,receipt['sourceBindings'],product=True,cache=cache))
        from aim_quality.graph import _source_scope
        _source_scope(task,[r['path'] for r in bindings])
        if receipt['status'] == 'completed':
            require(bindings == receipt['sourceBindings'], 'Recovery handoff cannot change product bindings.')
        delivery = copy.deepcopy(delivery)
        delivery['productBindings'] = bindings
        metadata = handoff_metadata(delivery,receipt)
    else:
        require(delivery["status"] == "review", "Review record requires a delivery in review.")
    record = {"version": 1, "scopeSha256": delivery["scopeSha256"],
              "sources": copy.deepcopy(delivery["productBindings"]),
              "implementers": copy.deepcopy([request["implementer"]] if "implementer" in request
                                            else request["implementers"]),
              **{key: copy.deepcopy(request[key]) for key in ("reviewer", "reviewMode", "findings")}}
    for key in ("exception", "notes", "observations", "outcomeAssessment"):
        if key in request:
            record[key] = copy.deepcopy(request[key])
    stage = "read" if handoff and task["kind"] == "read" else "delivery"
    record["originalRequirements"] = review_requirements(delivery, repo=repo, stage=stage)
    if metadata is not None:
        record['handoff'] = metadata
    _require_outcome_assessment(delivery, record, repo=repo, stage=stage)
    require(len((json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()) <= EVIDENCE_MAX_BYTES,
            "Review record exceeds the bounded evidence size.")
    def reviewed_reference(root, reference):
        pair=historical_sources.get(reference["path"])
        effective=pair[1] if pair is not None and pair[0]==reference else reference
        _ref(root, effective, product=True, cache=cache)
        return None, True
    policy = delivery.get("qualityPlan", {}).get("reviewPolicy", {"mode": "independent"})
    try:
        assessment = check_review(repo, record, [ref["path"] for ref in delivery["productBindings"]],
                                  require_independent=policy["mode"] == "independent",
                                  allowed_exceptions=("trivial",) if policy["mode"] == "self" else (),
                                  read_reference=reviewed_reference)
    except ValueError as exc:
        raise StoryError(f"Invalid structured review input: {exc}") from exc
    # A report must preserve negative findings. Only that explicit diagnostic
    # may remain here; the native validate consumer still requires eligibility.
    recorded_findings = {f"Unresolved material finding: {identifier}"
                         for identifier in assessment["unresolvedMaterialFindings"]}
    if record.get("outcomeAssessment", {}).get("status") in {"gap", "unproven"}:
        recorded_findings.add("Original product outcome remains " + record["outcomeAssessment"]["status"])
    failures = [message for message in assessment["diagnostics"] if message not in recorded_findings]
    require(not failures, "Review record requirements not met: " + "; ".join(failures))
    _finish_verification(repo, cache)
    require(before == _evidence_stamp(repo, FILE), "Review receipt changed during record creation.")
    return record


def save_review_record(repo, record):
    return save_artifact(repo, record, 'review')


def artifact_bytes(record, kind):
    require(kind in ('resume','review','model','self-check','probe','writes','accepted-revision','accepted-recheck'), 'Unsupported immutable artifact kind.')
    payload = (json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    require(len(payload) <= EVIDENCE_MAX_BYTES, "Review record exceeds the bounded evidence size.")
    sha = hashlib.sha256(payload).hexdigest()
    relative = f".aim/{kind}-{sha}.json"
    return payload, dict(path=relative, sha256=sha)


def save_artifact(repo, record, kind):
    """Save one immutable version, reusing identical bytes on retry."""
    repo = Path(repo).resolve()
    aim = repo / ".aim"
    require(aim.is_dir() and not aim.is_symlink(), "Unsafe or missing .aim directory.")
    payload, ref = artifact_bytes(record, kind)
    relative = ref['path']
    target = repo / relative
    descriptor, temporary = tempfile.mkstemp(prefix=".review-", dir=aim)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            pass  # Never replace an existing version, including a hostile link.
        return _ref(repo, ref)
    finally:
        os.unlink(temporary)

def _require_quality(repo, delivery, *, cache=None):
    results = _quality_assessment(repo, delivery, cache=cache)
    failures = [item for item in results if item["state"] != "passed"]
    require(not failures, "Quality requirements not met: " + "; ".join(
        f"{item.get('goalId', item.get('checkId'))} {item['state']}: {item['detail']}" for item in failures))
    return results


def _quality_assessment(repo, delivery, *, cache=None, core_only=False):
    from aim_quality.delivery import assess_checks, stages
    from aim_quality.goals import assess as assess_goals
    measurement_paths = {ref["path"] for record in (delivery, delivery.get("coreVerification", {}))
                         for ref in record.get("qualityMeasurements", [])}
    if cache is None:
        cache = _EvidenceCache(measurement_paths, measurement_paths=measurement_paths)
    def verified_read(root, reference):
        try:
            _ref(root, reference, product=True, cache=cache)
        except StoryError:
            # Changed product sources are a stale result. Changed observation
            # bytes must never be interpreted as authentic measurement data.
            if reference["path"] in measurement_paths:
                raise
            if reference["path"] not in cache:
                raise
            return None, False
        return cache.payloads.get(reference["path"]), True
    options = {"read_reference": verified_read, "scope_sha256": delivery["scopeSha256"]}
    def read_raw(root, reference):
        cache.retained_paths.add(reference["path"])
        cache.raw_paths.add(reference["path"])
        _ref(root, reference, cache=cache)
        return cache.payloads[reference["path"]], True
    plan = delivery.get("qualityPlan")
    goals = delivery.get("qualityGoals", [])
    def assess(record):
        refs, bindings = record.get("qualityMeasurements", []), record.get("productBindings", [])
        numeric = assess_goals(repo, goals, refs, bindings, **options)
        try:
            checks = assess_checks(repo, plan, refs, bindings, raw_read_reference=read_raw, **options) if plan else []
        except ValueError as exc:
            raise StoryError(str(exc)) from exc
        return numeric + checks
    if not plan:
        return assess(delivery)
    early = assess(delivery.get("coreVerification", {}))
    core_checks = {c["id"] for c in plan["checks"] if "core" in stages(c)}
    core_goals = {g for c in plan["checks"] if c["id"] in core_checks for g in c["goalIds"]}
    if core_only:
        return [r for r in early if r.get("checkId") in core_checks or r.get("goalId") in core_goals]
    current = assess(delivery)
    early_by_id = {r.get("goalId", r.get("checkId")): r for r in early}
    # Reuse current early observations only when their bound sources are included
    # in the final reviewed snapshot. New integration still needs its journey.
    bound = {r["path"]: r["sha256"] for r in delivery.get("productBindings", [])}
    early_bound = {r["path"]: r["sha256"]
                   for r in delivery.get("coreVerification", {}).get("productBindings", [])}
    reusable = bool(early_bound) and all(bound.get(p) == h for p, h in early_bound.items())
    checks_by_id = {c["id"]: c for c in plan["checks"]}
    for result in current:
        identifier = result.get("goalId", result.get("checkId"))
        eligible = identifier in core_goals or identifier in core_checks
        check = checks_by_id.get(identifier)
        if check and "delivery" in stages(check):
            eligible = eligible and bound == early_bound
        if result["state"] == "unmeasured" and reusable and eligible and identifier in early_by_id:
            result.update(early_by_id[identifier])
    # A later passing measurement cannot erase an unresolved failed early core.
    unresolved = [r for r in early if (r.get("checkId") in core_checks or r.get("goalId") in core_goals)
                  and r["state"] != "passed"]
    return current + [{**r, "detail": "Early core: " + r["detail"]} for r in unresolved]


def _require_core(repo, delivery, *, cache=None):
    if "qualityPlan" not in delivery:
        return
    results = _quality_assessment(repo, delivery, core_only=True, cache=cache)
    failures = [r for r in results if r["state"] != "passed"]
    require(not failures, "Early core verification not met; measure, correct or block for a decision: " +
            "; ".join(f"{r.get('goalId', r.get('checkId'))} {r['state']}" for r in failures))


def quality_result(repo, document, *, cache=None, delivery_id=None):
    if cache is None:
        cache = _verification_cache(document)
    records = []
    for delivery in document["deliveries"]:
        if not execution_active(document,delivery) or delivery_id not in (None, delivery["id"]):
            continue
        early = delivery.get("blockedFrom", delivery["status"]) == "in_progress"
        results = _quality_assessment(repo, delivery, core_only=early, cache=cache)
        plan = delivery.get("qualityPlan", {})
        coverage = ("current_contract" if {"caseCoverage", "reviewPolicy"} <= plan.keys()
                    else "legacy_review_structure_not_assessed" if "caseCoverage" in plan
                    else "legacy_case_coverage_not_assessed" if "primaryResult" in delivery.get("qualityPlan", {})
                    else "legacy_primary_result_not_assessed" if "qualityPlan" in delivery
                    else "legacy_not_assessed")
        records.append({"deliveryId": delivery["id"],
                        "planCoverage": coverage,
                        "goals": [r for r in results if "goalId" in r],
                        "checks": [r for r in results if "checkId" in r],
                        "nextAction": "correct_or_decide" if any(r["state"] != "passed" for r in results)
                                      else "review" if early else "continue_validation"})
    _finish_verification(repo, cache)
    return {"deliveries": records}


def _read_store(repo):
    """Read one unambiguous snapshot. The operation determines the validation scope."""
    def unique_keys(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate key in product backlog.")
        return obj

    repo = Path(repo).resolve()
    from aim_quality.files import authoritative
    authoritative(repo)
    require(not (repo / ".aim").is_symlink(), ".aim must not be a symbolic link.")
    path = repo / FILE
    require(not path.is_symlink(), "Product backlog must not be a symbolic link.")
    if not path.exists():
        return _empty(), None
    try:
        payload = read_evidence(repo, FILE, MAX_PRODUCT_BACKLOG_BYTES)
        document = json.loads(payload, object_pairs_hook=unique_keys)
    except (OSError, ValueError, UnicodeError) as exc:
        raise StoryError(f"Cannot read product backlog: {exc}") from exc
    return document, hashlib.sha256(payload).hexdigest()


def load(repo, *, check_evidence=True, cache=None, live_id=None):
    repo = Path(repo).resolve()
    document, token = _read_store(repo)
    if token is None:
        return document, token
    validate_document(document)
    if check_evidence:
        verify_evidence(repo, document, cache=cache, live_id=live_id)
    return document, token


def _import(document, request):
    fields(request, (), ("intents", "epics", "stories"))
    require(bool(request), "Import must contain requirements.")
    definitions = {
        "intents": (("id", "statement"), ()),
        "epics": (("id", "intentId", "title", "outcome", "acceptanceCriteria"), ("outcomeClass", "nonGoals")),
        "stories": (("id", "epicId", "title", "persona", "need", "benefit", "acceptanceCriteria", "priority", "status"), ("dependsOn", "prerequisites", "corrects")),
    }
    for collection in definitions:
        incoming = request.get(collection, [])
        require(isinstance(incoming, list), "Imported requirements must be lists.")
        seen = []
        for raw in incoming:
            fields(raw, *definitions[collection])
            seen.append(raw["id"])
            current = next((item for item in document[collection] if item["id"] == raw["id"]), None)
            if collection == "stories" and current:
                raw = {**{key: copy.deepcopy(current[key]) for key in ("dependsOn", "prerequisites", "corrects") if key in current}, **raw}
            if collection == "epics":
                raw = {**raw,
                       "outcomeClass": raw.get("outcomeClass", current["outcomeClass"] if current else "Product"),
                       "nonGoals": raw.get("nonGoals", copy.deepcopy(current["nonGoals"]) if current else [])}
            if current and all(current.get(key) == value for key, value in raw.items()):
                continue
            if collection == "stories":
                require(raw["status"] in {"draft", "ready"}, "Import cannot set runtime or accepted Story status.")
                require(not current or current["status"] in {"draft", "ready"}, "Active or accepted Stories cannot be rewritten.")
            if collection == "intents":
                require(not any(delivery["status"] not in {"cancelled", "accepted", "completed"} and any(epic["intentId"] == raw["id"] for epic in delivery["epics"])
                                for delivery in document["deliveries"]), "An Intent with selected delivery scope is frozen.")
            if collection in {"stories", "epics"}:
                snapshot_key = collection
                require(not any(delivery["status"] not in {"cancelled", "accepted", "completed"} and any(item["id"] == raw["id"] for item in delivery[snapshot_key])
                                for delivery in document["deliveries"]), "Selected requirements are frozen; cancel the unapproved plan before refinement.")
                require(not current or current.get("status") != "closed", "Closed Epics cannot be rewritten.")
            item = copy.deepcopy(raw)
            item["revision"] = current["revision"] + 1 if current else 1
            if collection in {"epics", "stories"}:
                item["originalAcceptanceCriteria"] = copy.deepcopy(current["originalAcceptanceCriteria"] if current else raw["acceptanceCriteria"])
            if collection == "epics":
                item["status"] = "open"
            if current:
                document[collection][document[collection].index(current)] = item
            else:
                document[collection].append(item)
        unique(seen, "import identities")


def _closure_scope(document, epic, evidence):
    stories = [story for story in document["stories"] if story["epicId"] == epic["id"]]
    delivered = []
    for story in stories:
        if story['status'] == 'done' and 'work' in story:
            delivered.append(dict(story=_story_snapshot(story), storyDecision=story['work']['digest']))
            continue
        matches = [delivery for delivery in document["deliveries"] if delivery["status"] == "accepted"
                   and any(item["id"] == story["id"] for item in delivery["stories"])]
        reconciled = [r for r in document.get("reconciliations", []) if story["id"] in r["context"]["storyIds"]]
        require(story["status"] == "done" and len(matches) + len(reconciled) == 1,
                "Every Epic Story must be accepted before closure.")
        if matches:
            delivered.append({"story": _story_snapshot(story), "acceptanceSha256": matches[0]["acceptanceSha256"],
                              "authority": matches[0]["acceptance"]})
        else:
            record = reconciled[0]
            delivered.append({"story": _story_snapshot(story), "reconciliationId": record["id"],
                              "scopeSha256": record["scopeSha256"], "decisionEvidence": record["request"]["decisionEvidence"]})
    require(bool(stories), "An Epic without accepted Stories cannot close.")
    return {"epic": _epic_snapshot(epic), "delivered": delivered, "criteria": evidence}


def closure_preview(repo, request):
    fields(request, ("epicId",), ("criteria", "criteriaFrom"))
    cache = _verification_cache({}, request)
    document, store_hash = load(repo, cache=cache)
    epic = _by_id(document, "epics", request["epicId"])
    evidence = _coverage_evidence(repo, request, [ac["id"] for ac in epic["acceptanceCriteria"]], stories=False, epic_id=epic["id"], cache=cache)
    _finish_verification(repo, cache)
    return {"storeSha256": store_hash, "scopeSha256": digest(_closure_scope(document, epic, evidence))}


def _verify_disposition(repo, record, *, cache=None):
    from aim_quality.disposition import verify_decision
    authority = record["authority"]
    _authority(repo, authority, record["scopeSha256"], cache=cache)
    payload = read_evidence(repo, authority["path"], 16384)
    require(hashlib.sha256(payload).hexdigest() == authority["sha256"],
            "Owner disposition decision changed while reading.")
    try:
        verify_decision(record, payload)
    except ValueError as exc:
        raise StoryError(str(exc)) from exc


def disposition_context(repo, request):
    """Preview exact owner scope even when the obsolete product proof is stale."""
    from aim_quality.disposition import prepare, decision
    document, store_hash = load(repo, check_evidence=False)
    cache = _verification_cache(document)
    context, _ = prepare(document, request,
                         lambda candidate, plan: _change(repo, candidate, "plan", plan, cache=cache))
    scope = digest(context)
    _finish_verification(repo, cache)
    return {"storeSha256": store_hash, "context": context, "scopeSha256": scope,
            "decisionEvidence": decision(dict(context=context, scopeSha256=scope)),
            "nextStep": "Record the actual human decision as decisionEvidence, then apply the identical cancel/replace request with authority and this CAS; no acceptance, new approval or resource renewal is implied."}


def _dispose(repo, document, command, request, *, cache=None):
    from aim_quality.disposition import prepare
    fields(request, ("deliveryId", "reason", "authority"), ("replacement",))
    raw = {key: value for key, value in request.items() if key != "authority"}
    raw["operation"] = command
    try:
        context, candidate = prepare(document, raw,
                                     lambda target, plan: _change(repo, target, "plan", plan, cache=cache))
    except ValueError as exc:
        raise StoryError(str(exc)) from exc
    record = dict(context=context, scopeSha256=digest(context),
                  authority=copy.deepcopy(request["authority"]), at=now())
    _verify_disposition(repo, record, cache=cache)
    delivery = _by_id(candidate, "deliveries", request["deliveryId"])
    delivery["disposition"] = record
    document.clear()
    document.update(candidate)


def _change(repo, document, command, request, *, cache=None, confirmed_stop=False, capture_writes=False, scheduling=False, host_meter=None):
    from aim_quality.delivery_policy import DEFAULT_POLICY, normalize_policy
    from aim_quality.goals import validate_goals
    if command == "byob-connected":
        from aim_byob_connected import evaluate
        evaluate(document, request)
        return
    if command == "byob-pull":
        from aim_byob import merge
        merge(document, request)
        return
    if command in {"import", "refine"}:
        _import(document, request)
        return
    if command in {"cancel", "replace"}:
        delivery = _by_id(document, "deliveries", request.get("deliveryId"))
        if command == "cancel" and delivery["status"] == "planned":
            fields(request, ("deliveryId", "reason"))
            delivery.update(status="cancelled", reason=text(request["reason"], "Cancellation reason"))
        else:
            _dispose(repo, document, command, request, cache=cache)
        return
    if command == "plan":
        fields(request, ("id", "title", "goal", "storyIds", "planEvidence", "qualityPlan"), ("qualityGoals", "executionPlan", "deliveryPolicy", "requestContext", "protocol", "planApprovalRequested"))
        try:
            policy = normalize_policy(request.get("deliveryPolicy", DEFAULT_POLICY))
        except ValueError as exc:
            raise StoryError(str(exc)) from exc
        if policy["owner"]["kind"] == "agent":
            _ref(repo, policy["owner"]["mandate"], cache=cache)
        validate_goals(request.get("qualityGoals", []))
        identity(request["id"], "DI")
        require(not any(item["id"] == request["id"] for item in document["deliveries"]), "Delivery identity is already allocated.")
        require(isinstance(request["storyIds"], list) and 1 <= len(request["storyIds"]), "Select one or more Stories.")
        unique(request["storyIds"], "selected Stories")
        story_work.check_reconciled(document, request["storyIds"])
        for other in document["deliveries"]:
            if other["status"] in {"accepted", "cancelled", "completed"}:
                continue
            for story in other["stories"]:
                if story["id"] in request["storyIds"]:
                    raise StoryError(f"{story['id']} already belongs to nonterminal delivery {other['id']}. "
                                     "Continue that Story there or select different Stories.")
        selected = [_by_id(document, "stories", item) for item in request["storyIds"]]
        require(all(item["status"] == "ready" for item in selected), "Only refined ready Stories can be selected.")
        if "executionPlan" in request:
            try:
                from aim_quality.graph import validate_execution_plan
                validate_execution_plan(request["executionPlan"], selected, repo)
            except ValueError as exc:
                raise StoryError(str(exc)) from exc
        snapshot = validate_quality_plan(request["qualityPlan"], request.get("qualityGoals", []), selected,
                                         require_current_contract=True, repo=repo, cache=cache,
                                         execution_plan=request.get("executionPlan"))
        selected_epics = [_by_id(document, "epics", identifier) for identifier in dict.fromkeys(item["epicId"] for item in selected)]
        selected_intents = [_by_id(document, "intents", identifier) for identifier in dict.fromkeys(item["intentId"] for item in selected_epics)]
        require(all(item["status"] == "open" for item in selected_epics), "Selected Epics must be open.")
        delivery = {"id": request["id"], "title": text(request["title"], "Delivery title", 240),
                    "goal": text(request["goal"], "Delivery goal"), "status": "planned", "createdAt": now(),
                    "planEvidence": _refs(repo, request["planEvidence"], cache=cache),
                    "stories": [_story_snapshot(item) for item in selected],
                    "intents": [_intent_snapshot(item) for item in selected_intents],
                    "epics": [_epic_snapshot(item) for item in selected_epics]}
        delivery["qualityPlan"] = copy.deepcopy(request["qualityPlan"])
        if snapshot is not None:
            delivery["qualityPlan"]["projectChecks"] = snapshot
        # New scopes activate the product assessment. Historical scopes retain
        # their exact policy and hashes; callers cannot opt a new scope out.
        delivery["qualityPlan"]["reviewPolicy"]["outcomeAssessment"] = True
        delivery["deliveryPolicy"] = policy
        if "planApprovalRequested" in request:
            require(request["planApprovalRequested"] is True and approvals.human_decision(delivery, "approve"),
                    "Only mark a plan actually submitted for human approval.")
            delivery["planApprovalRequested"] = True
        if "qualityGoals" in request:
            delivery["qualityGoals"] = copy.deepcopy(request["qualityGoals"])
        if "executionPlan" in request:
            delivery["executionPlan"] = copy.deepcopy(request["executionPlan"])
        protocol=request.get('protocol','4.9')
        require(protocol in {'4.9','legacy'}, 'Unknown delivery protocol.')
        if protocol == '4.9':
            require('requestContext' in request, 'New 4.9 plans require original requestContext; explicit protocol=legacy preserves only the older, unassessed workflow.')
            from aim_quality.source_request import bind_context
            delivery['requestContext']=bind_context(repo,request['requestContext'],delivery['stories'],
                bind_reference=lambda ref:_ref(repo,ref,cache=cache),
                read_reference=lambda ref:read_evidence(repo,ref['path']))
            material=delivery['qualityPlan']['reviewPolicy']['mode']=='independent'
            require(not material or ('executionPlan' in delivery and any(a['kind']=='write' for a in delivery['executionPlan']['activities'])),
                    'New material 4.9 plans need an executable writer with an independent core review inside the same attempt.')
            delivery['workflow']=dict(version=1,coreReviewRequired=material)
        else:
            require('requestContext' not in request, 'Use the current protocol to bind the new request workflow.')
        delivery["scopeSha256"] = digest(_scope(delivery))
        document["deliveries"].append(delivery)
        return
    if command == "close-epic":
        fields(request, ("epicId", "authority"), ("criteria", "criteriaFrom"))
        epic = _by_id(document, "epics", request["epicId"])
        require(epic["status"] == "open", "Epic is already closed.")
        evidence = _coverage_evidence(repo, request, [ac["id"] for ac in epic["acceptanceCriteria"]], stories=False, epic_id=epic["id"], cache=cache)
        authority = _authority(repo, request["authority"], digest(_closure_scope(document, epic, evidence)), cache=cache)
        epic.update(status="closed", closure={"criteria": evidence, "authority": authority, "closedAt": now()})
        return
    if command == "model-budget":
        from aim_quality.model_budget import apply
        delivery = _by_id(document, "deliveries", request.get("deliveryId"))
        apply(document, delivery, request,
              bind_evidence=lambda refs: _refs(repo, refs, cache=cache),
              read_reference=lambda ref: read_evidence(repo, _ref(repo, ref, cache=cache)["path"]), at=now())
        return
    if command in {'core-checkpoint','core-review','expand-core'}:
        from aim_quality.core_review import change
        delivery=_by_id(document,'deliveries',request.get('deliveryId'))
        if command in ('core-checkpoint','expand-core'):
            from aim_quality.core_review import writer
            from aim_quality.model_pool import attempt_mismatch
            task, receipt = writer(delivery, request.get('activityId'), request.get('attempt'))
            require(not attempt_mismatch(receipt), 'Rejected launch or model mismatch. Resolve this attempt before continuing.')
            graph = project_graph(repo, document, None, delivery['id'], include_assignments=False,
                                  check_reference=lambda ref: _ref(repo,ref,product=True,cache=cache))
            require(_by_id(graph, 'activities', task['id'])['status'] == 'running',
                    'Core inputs are stale. Recheck prerequisites before continuing.')
            from aim_quality.write_scope import check
            check(repo, document, delivery, request)
        if command == 'core-checkpoint':
            from aim_quality.workspaces import bind_integration
            request = bind_integration(repo, delivery, request)
        change(repo,delivery,command,request,
            bind_sources=lambda paths:_source_bindings(repo,paths,cache=cache),
            bind_evidence=lambda refs:_refs(repo,refs,cache=cache),
            read_reference=lambda ref:read_evidence(repo,_ref(repo,ref,cache=cache)['path']),
            retain_sources=lambda refs,commit:_orchestration_checkpoint(repo,refs,commit),
            check_reference=lambda ref:_ref(repo,ref,product=True,cache=cache),at=now())
        return
    if command == "orchestrate":
        from aim_quality.orchestration_runtime import change_orchestration
        delivery = _by_id(document, "deliveries", request.get("deliveryId"))
        change_orchestration(document, delivery, request,
            bind_sources=lambda paths: _source_bindings(repo, paths, cache=cache),
            bind_evidence=lambda refs: _refs(repo, refs, cache=cache),
            bind_authority=lambda authority, decision: _orchestration_authority(repo, authority, decision, delivery, cache=cache),
            check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache), at=now(),
            read_reference=lambda ref: read_evidence(repo, _ref(repo, ref, cache=cache)["path"]),
            retain_sources=lambda refs, commit: _orchestration_checkpoint(repo, refs, commit))
        return
    if command == "activity":
        require(isinstance(request, dict) and "deliveryId" in request, "Activity request requires a delivery ID.")
        delivery = _by_id(document, "deliveries", request["deliveryId"])
        try:
            from aim_quality.orchestration_runtime import check_activity, record_start
            from aim_quality.model_pool import observation_update
            execution = None
            if request.get("status") == "running" and not observation_update(request):
                task = next((a for a in delivery.get("executionPlan", {}).get("activities", [])
                             if a["id"] == request.get("activityId")), None)
                if task:
                    story_work.check_reconciled(document, task["storyIds"])
                check_activity(document, delivery, request,
                               check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache))
                from aim_quality.host_execution import check_session
                check_session(document, request)
                if delivery.get('orchestrationActivation', {}).get('hostExecution'):
                    require('host' in request, 'This activation requires live host observations on every start.')
                    if capture_writes or scheduling:
                        from aim_quality.host_execution import check_meter
                        check_meter(delivery['orchestrationActivation']['hostExecution'], host_meter)
                if task and 'host' in request:
                    from aim_quality.host_execution import check_start
                    execution = check_start(repo, document, delivery, task, request, committing=capture_writes, scheduling=scheduling)
                    request = {k: v for k, v in request.items() if k != 'host'}
            if request.get("status") == "completed":
                from aim_quality.workspaces import bind_integration
                from aim_quality.write_scope import check
                check(repo, document, delivery, request)
                request = bind_integration(repo, delivery, request)
            from aim_quality.graph import change_activity
            change_activity(repo, delivery, request, confirmed_stop=confirmed_stop,
                            bind_sources=lambda paths: _source_bindings(repo, paths, cache=cache),
                            bind_evidence=lambda refs: _refs(repo, refs, cache=cache), at=now(),
                            check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache), document=document,
                            read_reference=lambda ref: (_ref(repo,ref,product=True,cache=cache),cache.payloads.get(ref['path']))[1])
            if request.get("status") == "running" and not observation_update(request):
                if execution:
                    from aim_quality.host_execution import reserve
                    reserve(delivery, delivery["activityReceipts"][-1], execution)
                    if capture_writes:
                        execution['dispatchId'] = delivery['activityReceipts'][-1]['dispatchId']
                if capture_writes:
                    from aim_quality.write_scope import capture
                    capture(repo, delivery, delivery["activityReceipts"][-1])
                record_start(document, delivery, request, delivery["activityReceipts"][-1])
        except ValueError as exc:
            raise StoryError(str(exc)) from exc
        return execution
    required = {"approve": ("authority",), "review": (), "validate": ("evidence",),
                "acceptance": ("evidence",), "accept": ("authority",), "measure": ("qualityMeasurements",),
                "rework": ("reason",), "block": ("reason",), "unblock": ("reason",)}
    require(command in required, "Unknown Story command.")
    optional = {"review": ("bindings", "sourcePaths"),
                "validate": ("acceptance",),
                "measure": ("bindings", "sourcePaths", "response"),
                "acceptance": ("qualityMeasurements", "criteria", "criteriaFrom", "howToTest")}
    fields(request, ("deliveryId", *required[command]), optional.get(command, ()))
    delivery = _by_id(document, "deliveries", request["deliveryId"])
    status = delivery["status"]
    if command in ("approve", "unblock", "accept"):
        story_work.check_reconciled(document, (s["id"] for s in delivery["stories"]))
    if command == "approve":
        require(status == "planned", "Gate A/B approval requires a planned delivery.")
        delivery["approval"] = _authority(repo, request["authority"], delivery["scopeSha256"], cache=cache,
                                          delivery=delivery, operation="approve")
        delivery["status"] = "in_progress"
    elif command == "review":
        require(status == "in_progress", "Review requires implementation in progress.")
        _require_activity_completion(repo, delivery, cache=cache, document=document)
        _require_core(repo, delivery, cache=cache)
        _one_input(request, "bindings", "sourcePaths")
        delivery["productBindings"] = (_source_bindings(repo, request["sourcePaths"], cache=cache) if "sourcePaths" in request
                                       else _refs(repo, request["bindings"], product=True, cache=cache))
        if "projectChecks" in delivery.get("qualityPlan", {}):
            from aim_quality.project_checks import check_sources
            try:
                check_sources(delivery["qualityPlan"]["projectChecks"], delivery["productBindings"])
            except ValueError as exc:
                raise StoryError(str(exc)) from exc
        delivery["status"] = "review"
    elif command == "validate":
        require(status == "review", "Validation requires Reviewer completion.")
        if "qualityPlan" in delivery:
            failures = [r for r in _quality_assessment(repo, delivery, cache=cache)
                        if r["state"] in {"failed", "stale", "mismatch"}]
            require(not failures, "Recorded quality failure requires rework or a blocked decision before validation.")
        delivery["reviewEvidence"] = _refs(repo, request["evidence"], cache=cache)
        from aim_quality.behavior import require_integrated
        require_integrated(repo, delivery)
        delivery["status"] = "validation"
        if "acceptance" in request:
            acceptance = request["acceptance"]
            fields(acceptance, ("evidence",), ("qualityMeasurements", "criteria", "criteriaFrom", "howToTest"))
            _change(repo, document, "acceptance", {"deliveryId": delivery["id"], **acceptance}, cache=cache)
    elif command == "measure":
        require(status in {"in_progress", "review", "validation"}, "Record measurements during core implementation or review/validation.")
        refs = _refs(repo, request["qualityMeasurements"], cache=cache)
        if status == "in_progress":
            require("qualityPlan" in delivery, "Early measurement requires a planned quality contract.")
            _one_input(request, "bindings", "sourcePaths")
            bindings = (_source_bindings(repo, request["sourcePaths"], cache=cache) if "sourcePaths" in request
                        else _refs(repo, request["bindings"], product=True, cache=cache))
            previous = delivery.get("coreVerification")
            if previous:
                text(request.get("response"), "Correction or owner-decision response")
                delivery.setdefault("coreVerificationHistory", []).append(previous)
            record = {"productBindings": bindings, "qualityMeasurements": refs, "at": now()}
            if "response" in request:
                record["response"] = text(request["response"], "Correction or owner-decision response")
            delivery["coreVerification"] = record
            _quality_assessment(repo, delivery, core_only=True, cache=cache)  # Keep failures as observations.
        else:
            require(not any(k in request for k in ("bindings", "sourcePaths", "response")),
                    "Review measurements use the reviewed snapshot; rework before corrections.")
            require("qualityMeasurements" not in delivery or delivery["qualityMeasurements"] == refs,
                    "Rework before replacing recorded measurements; retain earlier results in history.")
            delivery["qualityMeasurements"] = refs
            _quality_assessment(repo, delivery, cache=cache)
    elif command == "acceptance":
        require(status == "validation", "PO acceptance requires TDO validation.")
        delivery["validationEvidence"] = _refs(repo, request["evidence"], cache=cache)
        if "howToTest" in request:
            delivery["howToTest"] = text(request["howToTest"], "Opening and test instructions", 1200)
        expected = [(story["id"], ac["id"]) for story in delivery["stories"] for ac in story["acceptanceCriteria"]]
        delivery["criterionEvidence"] = _coverage_evidence(
            repo, request, expected, stories=True, cache=cache,
            scope_sha256=delivery["scopeSha256"], binding_sha256=digest(delivery["productBindings"]))
        if "qualityMeasurements" in request:
            refs = _refs(repo, request["qualityMeasurements"], cache=cache)
            require("qualityMeasurements" not in delivery or delivery["qualityMeasurements"] == refs,
                    "Rework before replacing recorded measurements; retain earlier results in history.")
            delivery["qualityMeasurements"] = refs
        _require_quality(repo, delivery, cache=cache)
        from aim_story_links import incoming_context, corrections_ready
        incoming = incoming_context(repo, delivery['id'], [s['id'] for s in delivery['stories']])
        if incoming:
            require(corrections_ready(repo, delivery['id']), 'Linked corrections need current reviewed proof before original acceptance.')
            delivery['correctionContextSha256'] = digest(incoming)
        delivery["acceptanceSha256"] = digest(_acceptance_scope(delivery))
        delivery["status"] = "acceptance"
    elif command == "accept":
        require(status == "acceptance", "Gate E acceptance requires reviewed, validated delivery evidence.")
        require(not any('work' in _by_id(document, 'stories', s['id']) for s in delivery['stories']),
                'Use finish for the remaining individual Stories without changing earlier decisions.')
        from aim_story_links import incoming_context, corrections_ready
        incoming = incoming_context(repo, delivery['id'], [s['id'] for s in delivery['stories']])
        require(delivery.get('correctionContextSha256') == (digest(incoming) if incoming else None),
                'Original correction context changed; rework and revalidate before a fresh owner decision.')
        require(not incoming or corrections_ready(repo, delivery['id']), 'Linked corrections are not ready for original acceptance.')
        delivery["acceptance"] = _authority(repo, request["authority"], delivery["acceptanceSha256"], cache=cache,
                                           delivery=delivery, operation="accept")
        delivery.update(status="accepted", acceptedAt=now())
    elif command == "rework":
        prior_phase = delivery.get("blockedFrom") if status == "blocked" else status
        latest = {r['activityId']: r for r in delivery.get('activityReceipts', [])}
        recovery = (prior_phase == 'in_progress' and 'executionPlan' in delivery
                    and bool(delivery.get('reworkHistory')) and 'activityReworkRevision' not in delivery)
        require(not any(r['status'] == 'running' for r in delivery.get('activityReceipts', [])),
                'Rework cannot invalidate an actual running activity; reconcile that worker first.')
        tasks = {a['id']: a for a in delivery.get('executionPlan', {}).get('activities', [])}
        current_round = delivery.get('activityReworkRevision', 0)
        pre_review = (prior_phase == 'in_progress' and any(
            tasks.get(identifier, {}).get('kind') == 'write'
            and receipt['status'] in {'completed', 'failed'}
            and receipt.get('reworkRevision', 0) == current_round
            for identifier, receipt in latest.items()))
        require(prior_phase in {"review", "validation", "acceptance"} or recovery or pre_review,
                "Rework requires an unaccepted review/validation/acceptance phase, a terminal write in the current pre-review round, or explicit recovery of an older rework round.")
        record = {"reason": text(request["reason"], "Rework reason"), "from": prior_phase, "at": now()}
        if status == "blocked":
            record["blockedReason"] = delivery.pop("reason")
            delivery.pop("blockedFrom")
        for key in ("productBindings", "reviewEvidence", "validationEvidence", "criterionEvidence", "qualityMeasurements", "acceptanceSha256", "correctionContextSha256", "howToTest"):
            if key in delivery:
                record[key] = delivery.pop(key)
        # The old core remains an observation, never current-round permission.
        # A pending human check must still be established on the corrected result.
        if pre_review and 'coreVerification' in delivery:
            delivery.setdefault('coreVerificationHistory', []).append(delivery.pop('coreVerification'))
        delivery.setdefault("reworkHistory", []).append(record)
        if 'executionPlan' in delivery:
            delivery['activityReworkRevision'] = len(delivery['reworkHistory'])
        delivery["status"] = "in_progress"
    elif command == "block":
        require(status in {"in_progress", "review", "validation", "acceptance"}, "Only active delivery work can be blocked.")
        delivery.update(status="blocked", blockedFrom=status, reason=text(request["reason"], "Block reason"))
    elif command == "unblock":
        require(status == "blocked", "Delivery is not blocked.")
        delivery["status"] = delivery.pop("blockedFrom")
        delivery["reason"] = text(request["reason"], "Resolution reason")
    effective = delivery.get("blockedFrom", delivery["status"])
    if effective not in {"planned", "cancelled"}:
        for snapshot in delivery["stories"]:
            item = _by_id(document, "stories", snapshot["id"])
            if 'work' not in item:
                item['status'] = 'done' if effective == 'accepted' else effective
            elif effective in ('review','validation','acceptance'):
                story_work.follow_review(item, delivery)



def model_budget_context(repo, request):
    from aim_quality.model_budget import context, decision_payload
    document, store_hash = load(Path(repo).resolve(), live_id=request['deliveryId'])
    delivery = _by_id(document, 'deliveries', request['deliveryId'])
    value = context(document, delivery, request)
    return dict(storeSha256=store_hash, scopeSha256=digest(value), context=value,
                decisionEvidence=decision_payload(value),
                qualification='Preview only. Record the actual scoped owner answer before applying model-budget.')

def reconciliation_context(repo, request):
    from aim_quality.reconciliation import build_context
    repo = Path(repo).resolve()
    document, store_hash = load(repo, check_evidence=False)
    cache = _verification_cache(document)
    context = build_context(repo, document, request, cache)
    _finish_verification(repo, cache)
    return {"storeSha256": store_hash, **context,
            "qualification": "Present authorization only; no original activation or past gates asserted."}


def dispatch_check(repo, request, expected_sha256=None):
    """Read-only start simulation; a fresh CAS activity start is still required."""
    repo = Path(repo).resolve()
    document, store_hash = load(repo, check_evidence=False)
    require(store_hash == expected_sha256, "Stale dispatch check digest; recover current receipt.")
    require(request.get("status") == "running", "Dispatch check requires an activity start request.")
    require('modelObservation' not in request, 'Dispatch check validates a new start, not an observation update.')
    cache = _verification_cache(document)
    verify_evidence(repo, document, cache=cache, live_id=request["deliveryId"])
    candidate = copy.deepcopy(document)
    execution = _change(repo, candidate, "activity", request, cache=cache)
    validate_document(candidate)
    verify_evidence(repo, candidate, cache=cache, live_id=request["deliveryId"])
    delivery = _by_id(candidate, "deliveries", request["deliveryId"])
    _finish_verification(repo, cache)
    from aim_quality.write_scope import capture
    capture(repo, delivery, delivery['activityReceipts'][-1], preview=True)
    from aim_quality.focus import delivery_advice
    task = _by_id(delivery["executionPlan"], "activities", request["activityId"])
    from aim_quality.sizing import assignment_packages
    packages = assignment_packages(delivery, delivery['activityReceipts'][-1])
    return {"eligible": True, "committed": False, "storeSha256": store_hash,
            **({"execution": execution} if execution else {}),
            **({"workPackages": packages} if packages else {}),
            "deliveryId": delivery["id"], "scopeSha256": delivery["scopeSha256"],
            "advice": delivery_advice(repo, task["paths"], role=task["role"]),
            "prospectiveAttempt": delivery["activityReceipts"][-1],
            "nextStep": "Record this exact activity start under the unchanged CAS digest before host dispatch; this check neither launches nor reserves a worker."}


def _delivery_target(command, request):
    if command == "replace":
        return request["replacement"]["id"]
    if command == "plan":
        return request["id"]
    return request.get("deliveryId")


def _checked_revision(repo, document, identifier, commit):
    from aim_quality.deferral import latest_event
    delivery = _by_id(document, 'deliveries', identifier)
    require(delivery['status'] == 'acceptance', 'Only a pending delivery can be accepted.')
    scope = approvals.revision_scope(delivery, latest_event(document, identifier), commit)
    sources = delivery['productBindings']
    _orchestration_checkpoint(repo, sources, commit, regular_files=True)
    return scope


def _resume_decision(repo, document, delivery, source, cache, reason):
    """Stage the focus change in the same transaction as the owner's decision."""
    from aim_quality.deferral import apply, context
    resume = context(document, delivery, 'resume', source)
    body = dict(deliveryId=delivery['id'], action='resume', originalRequest=source,
                contextSha256=digest(resume), reason=reason,
                authority=dict(kind='user', **source, scopeSha256=digest(resume)))
    apply(document, body, bind_request=lambda r: _request_source(repo, r, cache=cache),
          bind_authority=lambda a, sha: _authority(repo, a, sha, cache=cache),
          bind_candidate=None, change=None, at=now())


def _check_unpinned_history(repo, delivery, report):
    """Find the reviewed bytes in the selected commit's history without a checkout."""
    original = {r['path']: r['sha256'] for r in delivery['productBindings']}
    current = {r['path']: r['sha256'] for r in report['sources']}
    require(any(current[path] != sha for path, sha in original.items()),
            'These files match the original review. Use approvals --candidate-commit '
            'and accept-revision for that decision.')
    # Only revisions touching a bound path can introduce a matching snapshot.
    # All paths have already passed the regular-file and literal-path checks.
    commit = report['commit']
    history = _checkpoint_git(repo, '--literal-pathspecs', 'rev-list', '--full-history',
                              commit, '--', *original)
    hashes = {}
    for ancestor in history.decode('ascii').splitlines():
        if ancestor == commit:
            continue
        entries = _checkpoint_git(repo, '--literal-pathspecs', 'ls-tree', '-lz', ancestor, '--', *original)
        remaining = original.copy()
        for entry in entries.split(b'\0'):
            if not entry:
                continue
            metadata, _, name = entry.partition(b'\t')
            mode, kind, oid, size = metadata.split()
            if mode not in (b'100644', b'100755') or kind != b'blob' or int(size) > EVIDENCE_MAX_BYTES:
                break
            if oid not in hashes:
                blob = _checkpoint_git(repo, 'cat-file', 'blob', oid.decode('ascii'))
                hashes[oid] = hashlib.sha256(blob).hexdigest()
            if remaining.pop(os.fsdecode(name), None) != hashes[oid]:
                break
        else:
            if not remaining:
                return
    raise StoryError('No ancestor matches the original reviewed files. Check the selected '
                     'revision and whether the local Git history is complete.')


def _recheck_scope(repo, document, delivery, event, ref, review, source, cache, *, check_git):
    answer = _request_source(repo, source, cache=cache)['request']
    prior = set()
    if check_git:
        # Apply the new admission rules to previews and writes. Completed decisions
        # remain auditable under their original contract, even without Git history.
        history = [e for e in document.get('deliveryDeferrals', []) if e['deliveryId'] == delivery['id']]
        prior = approvals.prior_evidence(delivery, history)
        message = (answer['threadId'], answer['messageId'])
        for previous in history:
            original = _request_source(repo, previous['context']['originalRequest'], cache=cache)['request']
            require(message != (original['threadId'], original['messageId']),
                    'Use the owner message accepting this recheck. The earlier focus request is already recorded.')
        require(source['sha256'] not in prior,
                'Use the owner message accepting this recheck, separate from earlier evidence.')

    def pairs(items):
        require(len(items) == len(dict(items)), 'Duplicate key in recheck evidence.')
        return dict(items)

    def read_verified(reference):
        _ref(repo, reference, cache=cache)
        raw = read_evidence(repo, reference['path'])
        require(hashlib.sha256(raw).hexdigest() == reference['sha256'], 'Recheck evidence changed.')
        return json.loads(raw, object_pairs_hook=pairs)

    report = read_verified(ref)
    assessment = read_verified(review)
    # The reviewer inspects the complete report, including the commit, all
    # criterion observations and their exact evidence references.
    fields(assessment, ('version', 'sources', 'reviewMode', 'reviewer', 'implementers',
                        'findings', 'outcomeAssessment'))
    require(assessment['sources'] == [ref], 'Review must cover this exact recheck report.')
    result = check_review(repo, assessment, [ref['path']], require_independent=True)
    require(result['eligible'], 'Recheck review failed: ' + '; '.join(result['diagnostics']))
    scope = approvals.recheck_scope(delivery, event, report, ref, source,
        verify_refs=lambda refs: _refs(repo, refs, cache=cache), prior_artifacts=prior)
    scope['review'] = review
    if check_git:
        require(delivery['status'] == 'acceptance', 'Only a pending delivery can be rechecked.')
        _orchestration_checkpoint(repo, report['sources'], scope['commit'], regular_files=True)
        if scope['originalCommit']:
            _checkpoint_git(repo, 'merge-base', '--is-ancestor', scope['originalCommit'], scope['commit'])
        else:
            _check_unpinned_history(repo, delivery, report)
    return scope


def _verify_recheck(repo, document, delivery, cache):
    """Audit retained evidence without requiring a later checkout to match either release."""
    decision = delivery['acceptance']
    record = json.loads(read_evidence(repo, decision['path']))
    events = [e for e in document['deliveryDeferrals'] if e['deliveryId'] == delivery['id']]
    require(len(events) >= 2 and events[-1]['action'] == 'resume' and decision['kind'] == 'user'
            and isinstance(record, dict) and isinstance(record.get('scope'), dict),
            'Missing recheck decision history.')
    last = events[-1]
    source = last['context']['originalRequest']
    scope = _recheck_scope(repo, document, delivery, events[-2], record['scope'].get('recheck'),
                           record['scope'].get('review'), source, cache, check_git=False)
    require(record == approvals.recheck_record(scope)
            and all(last['authority'][k] == source[k] for k in ('path','sha256'))
            and last['context']['candidateSha256'] == events[-2]['context']['candidateSha256'],
            'Recheck decision differs from the deferred candidate or owner request.')
    return approvals.recheck_summary(scope)


def _accept_recheck(repo, document, request, cache):
    from aim_quality.deferral import latest_event
    from aim_quality.behavior import require_integrated
    fields(request, ('deliveryId', 'recheck', 'review', 'authority'))
    delivery = _by_id(document, 'deliveries', request['deliveryId'])
    authority = request['authority']
    fields(authority, ('kind', 'path', 'sha256', 'scopeSha256'))
    require(authority['kind'] == 'user', 'Recheck acceptance requires a human owner.')
    source = {k: authority[k] for k in ('path','sha256')}
    scope = _recheck_scope(repo, document, delivery, latest_event(document, delivery['id']),
                           request['recheck'], request['review'], source, cache, check_git=True)
    _authority(repo, authority, digest(scope), cache=cache)
    # The original acceptance scope and its immutable evidence were verified while
    # deferred. Do not present the later files as the original reviewer's sources.
    require_integrated(repo, delivery)
    _resume_decision(repo, document, delivery, source, cache,
                     'Owner accepted the original requirements on recheck at ' + scope['commit'])
    ref = save_artifact(repo, approvals.recheck_record(scope), 'accepted-recheck')
    return (dict(deliveryId=delivery['id'], authority=dict(kind='user', **ref,
                 scopeSha256=delivery['acceptanceSha256'])), approvals.recheck_summary(scope))


def _accept_revision(repo, document, request, cache):
    """Resolve deferral and Gate E together. Never install the reviewed tree."""
    fields(request, ('deliveryId', 'candidateCommit', 'authority'))
    identifier = request['deliveryId']
    scope = _checked_revision(repo, document, identifier, request['candidateCommit'])
    authority = _authority(repo, request['authority'], digest(scope), cache=cache)
    require(authority['kind'] == 'user', 'Historical decisions require human authority.')
    source = {k: authority[k] for k in ('path', 'sha256')}
    _request_source(repo, source, cache=cache)
    delivery = _by_id(document, 'deliveries', identifier)
    # Keep the original focus journal compatible with earlier readers. The
    # transition and revision record both reference the original owner message.
    record = approvals.revision_record(scope, source)
    _resume_decision(repo, document, delivery, source, cache,
                     'Resolve the owner decision only for reviewed Git revision ' + scope['candidateCommit'])
    cache.revision_commit = scope['candidateCommit']
    cache.revision_sources = {r['path']: r['sha256'] for r in delivery['productBindings']}
    try:
        from aim_quality.binding_relocation import verify_records
        from aim_quality.behavior import require_integrated
        _refs(repo, delivery['productBindings'], product=True, cache=cache)
        verify_records(delivery, lambda ref: _ref(repo, ref, product=True, cache=cache),
                       lambda refs: _refs(repo, refs, cache=cache))
        require_integrated(repo, delivery)
        _require_review(repo, delivery, cache=cache, document=document)
        if delivery.get('qualityGoals') or delivery.get('qualityPlan'):
            _require_quality(repo, delivery, cache=cache)
    finally:
        cache.revision_sources = None
        cache.revision_commit = None
    ref = save_artifact(repo, record, 'accepted-revision')
    return dict(deliveryId=identifier, authority=dict(kind='user', **ref, scopeSha256=delivery['acceptanceSha256']))


def _story_action(repo, document, command, request, cache):
    """Check only the product scope at issue. No dispatch, attempt or Git checkout."""
    from aim_story_links import incoming_context, corrections_ready, catalog
    from aim_quality.project_checks import select
    from aim_observations import load as load_observations
    links = None
    verified = set()

    def bind(paths):
        refs = _source_bindings(repo, paths, cache=cache)
        require(all(not r['path'].startswith('.aim/') for r in refs), 'Check the actual product.')
        return refs

    def verify(story, delivery, work, measurements):
        historical = work['proof'].get('historical', False)
        refs = work['sources'] if historical else _refs(repo, work['sources'], product=True, cache=cache)
        if not delivery:
            if has_project_checks(repo):
                rules = select(read_evidence(repo, PROJECT_CHECKS), [r['path'] for r in refs])['rules']
                require(not rules, 'Use the managed plan for required project checks.')
            require(not story.get('corrects'), 'Use the managed correction with its original links.')
            return
        nonlocal links
        if links is None:
            observations, _ = load_observations(repo)
            links = (observations, catalog(document, observations))
        if story.get('corrects'):
            from aim_story_links import validate_links
            validate_links([story], document, links[0])
        if incoming_context(repo, delivery['id'], [story['id']], records=links[1]):
            require(corrections_ready(repo, delivery['id']), 'Verify outstanding linked corrections.')
        if 'acceptanceSha256' in work['proof']:
            require(delivery['status'] == 'acceptance' and
                    work['proof']['acceptanceSha256'] == delivery['acceptanceSha256'],
                    'Review changed since the Story decision.')
            for key in ('reviewEvidence', 'validationEvidence'):
                _refs(repo, delivery[key], cache=cache)
            for row in delivery['criterionEvidence']:
                if row['storyId'] == story['id']:
                    _refs(repo, row['evidence'], cache=cache)
            if not historical and delivery['id'] not in verified:
                _require_review(repo, delivery, cache=cache, document=document)
                _require_quality(repo, delivery, cache=cache)
                verified.add(delivery['id'])
            return
        if historical:
            # The Story was already independently checked on entry to Review.
            return
        if measurements is not None:
            work['proof']['measurements'] = _refs(repo, measurements, cache=cache)
        from aim_quality.project_checks import check_sources, review_exclusions
        from aim_quality.behavior import require_integrated
        plan = delivery.get('qualityPlan', {})
        if 'projectChecks' in plan:
            check_sources(plan['projectChecks'], refs)
        if plan.get('projectExclusions'):
            review_exclusions(plan['projectExclusions'], work['proof'].get('projectExclusions'),
                              [r['path'] for r in refs], 'independent')
        target = dict(delivery, productBindings=refs, reviewEvidence=delivery.get('reviewEvidence', []))
        require_integrated(repo, target)
        if 'measurements' in work['proof']:
            target['qualityMeasurements'] = work['proof']['measurements']
            for ref in target['qualityMeasurements']:
                cache.retained_paths.add(ref['path'])
                cache.measurement_paths.add(ref['path'])
                cache.payloads[ref['path']] = read_evidence(repo, ref['path'])
        relevant = [check for check in delivery.get('qualityPlan', {}).get('checks', [])
                    if not check.get('criteria') or any(c.startswith(story['id']+'/') for c in check['criteria'])]
        required = {check['id'] for check in relevant}
        required.update(g for check in relevant for g in check.get('goalIds', []))
        for result in _quality_assessment(repo, target, cache=cache):
            key = result.get('goalId', result.get('checkId'))
            if key in required:
                require(result['state']=='passed', f"Resolve {key} before accepting {story['id']}: {result['detail']}")

    try:
        story_work.apply(document, command, request, bind=bind, verify=verify, now=now())
    except ValueError as exc:
        raise StoryError(str(exc)) from exc


def _encode_store(candidate):
    payload = (json.dumps(candidate, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()
    if MAX_PRODUCT_BACKLOG_BYTES is not None and len(payload) > MAX_PRODUCT_BACKLOG_BYTES:
        # Keep the complete history within the same byte limit when
        # only indentation would prevent the write.
        payload = (json.dumps(candidate, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()
    require(MAX_PRODUCT_BACKLOG_BYTES is None or len(payload) <= MAX_PRODUCT_BACKLOG_BYTES, "Product backlog exceeds the bounded store size.")
    return payload


def _commit_store(path, payload):
    descriptor, temporary = tempfile.mkstemp(prefix=".product-backlog-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _placement_index(document):
    """Index identity and current ownership, leaving historical records opaque."""
    require(isinstance(document, dict) and document.get('productBacklogVersion') == '1.0'
            and type(document.get('revision')) is int and document['revision'] >= 0
            and isinstance(document.get('updatedAt'), str)
            and all(isinstance(document.get(k), list) for k in ('intents','epics','stories','deliveries')),
            'Unsupported or incomplete product backlog.')
    items = {s['id']: s for s in document['stories']}
    require(len(items) == len(document['stories']), 'Duplicate Story IDs.')
    owners = {}
    for delivery in document['deliveries']:
        if delivery['status'] == 'cancelled':
            continue
        for snapshot in delivery['stories']:
            sid = snapshot['id']
            require(sid not in owners, 'Ambiguous Story ownership: ' + sid)
            owners[sid] = delivery
    return items, owners


def _check_placement(story, owner, items, schema):
    sid = identity(story['id'], 'US')
    require(not schema_validate(story, schema) and story['revision'] > 0, 'Invalid Story: ' + sid)
    phase = owner.get('status')
    if owner:
        require(phase in PHASES and owner.get('scopeSha256'), 'Invalid ownership: ' + sid)
        snapshot = next(s for s in owner['stories'] if s['id'] == sid)
        require(snapshot == _story_snapshot(story), 'Changed Story requirements: ' + sid)
        tasks = owner.get('executionPlan', {}).get('activities', [])
        task_ids = {a['id'] for a in tasks}
        require(len(task_ids) == len(tasks) and all(
            r['activityId'] in task_ids and r['status'] in ('running','failed','completed')
            for r in owner.get('activityReceipts', [])), 'Invalid reservations: ' + sid)
    if 'work' in story:
        story_work.validate(story, owner)
    else:
        expected = owner.get('blockedFrom') if phase == 'blocked' else phase
        require(story['status'] == (expected or 'ready'), 'Check current Story status: ' + sid)
    require(all(items[dep]['status'] == 'done' for dep in story.get('dependsOn', []))
            and all(i['resolved'] or i.get('kind') == 'owner_assessment' or not i.get('blocking', True)
                    for i in story.get('prerequisites', [])), 'Unresolved Story prerequisite: ' + sid)


def _move_cards(repo, path, request, expected):
    """Called under the same lock as delivery writes. Never dispatch or grant authority."""
    ids = request.get('storyIds')
    require(isinstance(ids, list) and ids and all(isinstance(i, str) for i in ids),
            'Select the Stories to move.')
    unique(ids, 'Story IDs')
    tokens = request.get('ifUnchanged')
    if 'ifUnchanged' in request:
        require(isinstance(tokens, dict) and set(tokens) == set(ids),
                'Use the card versions for exactly the selected Stories.')
    document, current = _read_store(repo)
    if expected is not None or tokens is None:
        require(expected and expected == current, 'Stale product backlog digest. Read the selected cards with board.')
    schema = _schema()
    card_schema = dict(schema['$defs']['story'], **{'$defs': schema['$defs']})
    try:
        items, owners = _placement_index(document)
        for sid in ids:
            require(sid in items, 'Unknown Story: ' + sid)
            story, owner = items[sid], owners.get(sid, {})
            require(story_work.available(story, owner), 'Story unavailable or reserved: ' + sid)
            _check_placement(story, owner, items, card_schema)
            if tokens is not None:
                require(tokens[sid] == story_work.move_token(story, owner, items),
                        'Story changed. Recheck ' + sid + ' before moving this selection.')
        stamp = now()
        change = {k:v for k,v in request.items() if k != 'ifUnchanged'}
        story_work.apply(document, 'move', change, bind=None, verify=None, now=stamp,
                         selection=(items, owners))
        if 'backlogConnections' in document:
            from aim_byob_connected import validate_connections
            validate_connections(document)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise StoryError(str(exc)) from exc
    document.update(revision=document['revision'] + 1, updatedAt=stamp)
    payload = _encode_store(document)
    result = dict(document=document, storeSha256=hashlib.sha256(payload).hexdigest())
    _commit_store(path, payload)
    return result


def execute(repo, command, request, expected_sha256=None, *, brief_graph=False, meter=None):
    """Apply one CAS mutation under a process lock, atomically replacing one file."""
    repo = Path(repo).resolve()
    require(repo.is_dir(), "Repository directory does not exist.")
    from aim_quality.files import authoritative
    authoritative(repo)
    aim = repo / ".aim"
    require(not aim.is_symlink(), ".aim must not be a symbolic link.")
    aim.mkdir(exist_ok=True)
    path = repo / FILE
    with runtime_lock(path, timeout=5):
        if (isinstance(request, dict) and isinstance(request.get('storyIds'), list)
                and (command == 'finish' or (command == 'move' and request.get('column') == 'review'))):
            from aim_quality.task_queue import require_integrated
            require_integrated(repo, request['storyIds'])
        if (command == 'move' and isinstance(request, dict)
                and set(request) <= {'storyIds', 'column', 'note', 'ifUnchanged'}):
            return _move_cards(repo, path, request, expected_sha256)
        document, current_hash = load(repo, check_evidence=False)
        continuation_record=None
        worker_event = command == 'worker-event'
        if worker_event:
            from aim_quality.coordination import journal, resolve
            old, continuation_record = journal(document, request)
            if old:
                verify_evidence(repo, document, live_id=old['deliveryId'])
                return dict(storeSha256=current_hash, idempotent=True)
        if command=='continue':
            from aim_quality.continuation import replay,resolve
            old=replay(document,request)
            if old:
                verify_evidence(repo, document, live_id=old['deliveryId'])
                return {**status_result(document,current_hash, delivery_id=old['deliveryId']),'continuation':copy.deepcopy(old),'idempotent':True}
        require(current_hash == expected_sha256, "Stale product backlog digest; reload and recheck the same target and authority before retrying.")
        catalog = None
        if command == 'stage-plan':
            from aim_quality.coordination import stage_plan
            plan = stage_plan(repo, request)
            catalog = request.get('catalog')
            command, request = 'plan', plan
        host_meter = None
        if worker_event:
            host_stop = request["data"].get("state") if request["event"] == "stopped" and isinstance(request["data"], dict) else None
            command, request = resolve(repo, document, request)
            if meter is not None:
                from aim_quality.usage import allocate_start
                from aim_quality.review_proof import is_review_task
                delivery = _by_id(document,'deliveries',request['deliveryId'])
                task = _by_id(delivery['executionPlan'],'activities',request['activityId'])
                role = 'review' if is_review_task(task) else 'development'
                host_meter = meter([delivery])
                allocate_start(host_meter, role, request.get('modelSelection',{}).get('estimatedCost'))
            continuation_record['action'] = command
        if command=='continue':
            checked=_verification_cache(document)
            command,request,continuation_record=resolve(repo,document,current_hash,request,
                quality=lambda d:_quality_assessment(repo,d,core_only=d["status"]=="in_progress",cache=checked),
                graph=lambda identifier:project_graph(repo,document,current_hash,identifier,
                    check_reference=lambda ref:_ref(repo,ref,product=True,cache=checked)))
            _finish_verification(repo,checked)
        resuming = command == 'execution-focus' and isinstance(request, dict) and request.get('action') == 'resume'
        prepares_acceptance = (command == 'acceptance' or resuming or
                               (command == 'validate' and 'acceptance' in request))

        cache = _verification_cache(document, request, command=command)
        if command not in ("execution-focus", "accept-revision", "accept-recheck") and isinstance(request,dict) and request.get("deliveryId") and is_deferred(document,request["deliveryId"]):
            raise StoryError("Delivery is deferred with an outstanding owner decision; use an explicit safe execution-focus resume first.")
        if command in ("accept", "accept-revision", "accept-recheck"):
            verify_evidence(repo, document, cache=cache, live_id=request["deliveryId"])
        # A rejected delivery must be recoverable even if its discarded review
        # artifact changed. Rework removes those bindings, then validates all
        # remaining authority and evidence before committing.
        candidate = copy.deepcopy(document)
        revision_commit = request['candidateCommit'] if command == 'accept-revision' else None
        accepted_recheck = None
        if command == 'accept-recheck':
            request, accepted_recheck = _accept_recheck(repo, candidate, request, cache)
            command = 'accept'
        if command == 'accept-revision':
            request = _accept_revision(repo, candidate, request, cache)
            command = 'accept'
        if catalog is not None:
            _import(candidate, catalog)
            for collection in ('intents','epics','stories'):
                original = document[collection]
                require(candidate[collection][:len(original)] == original, 'Stage cannot change existing backlog items.')
            validate_document(candidate)

        def response_graph(store_hash):
            graph = project_graph(repo, candidate, store_hash, request["deliveryId"],
                                  include_assignments=not brief_graph,
                                  check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache))
            return _graph_receipt(graph) if brief_graph else graph

        execution = None
        if command in ('move', 'finish'):
            _story_action(repo, candidate, command, request, cache)
        elif worker_event and command == "heartbeat":
            delivery = _by_id(candidate, "deliveries", request["deliveryId"])
            receipt = next(r for r in reversed(delivery["activityReceipts"])
                           if r["activityId"] == request["activityId"] and r["attempt"] == request["attempt"])
            receipt["heartbeat"] = copy.deepcopy(request["signal"])
        elif command == 'execution-focus':
            from aim_quality.deferral import apply
            record,changed = apply(candidate,request,
                bind_request=lambda ref:_request_source(repo,ref,cache=cache),
                bind_authority=lambda auth,scope:_authority(repo,auth,scope,cache=cache),
                bind_candidate=lambda refs,commit:_orchestration_checkpoint(repo,refs,commit),
                change=lambda doc,cmd,body:_change(repo,doc,cmd,body,cache=cache),at=now())
            if not changed:
                validate_document(candidate)
                verify_evidence(repo, candidate, cache=cache, live_id=request["deliveryId"])
                return {**status_result(candidate,current_hash),'executionFocus':copy.deepcopy(record),'idempotent':True}
        elif command == 'repair-review':
            from aim_quality.review_proof import repair
            def read_bound(ref):
                _ref(repo,ref,product=True,cache=cache)
                return cache.payloads.get(ref['path'])
            def observe(ref):
                before = _evidence_stamp(repo,ref['path'],allow_missing=True)
                try:
                    payload = read_evidence(repo,ref['path'])
                except FileNotFoundError:
                    require(before == _evidence_stamp(repo,ref['path'],allow_missing=True),
                            'Retired proof changed during verification.')
                    cache[ref['path']] = (before,None)
                    return dict(path=ref['path'],expectedSha256=ref['sha256'],observedSha256=None)
                actual = hashlib.sha256(payload).hexdigest()
                _ref(repo,dict(path=ref['path'],sha256=actual),cache=cache)
                return dict(path=ref['path'],expectedSha256=ref['sha256'],observedSha256=actual)
            try:
                record,changed = repair(repo,candidate,request,
                    bind=lambda ref,product=False:_ref(repo,ref,product=product,cache=cache),
                    observe=observe,read_reference=read_bound,
                    check_graph=lambda doc,d:_require_repair_graph(repo,doc,d,request,cache=cache),
                    bind_authority=lambda auth,scope:_authority(repo,auth,scope,cache=cache),at=now())
            except ValueError as exc:
                raise StoryError(str(exc)) from exc
            if not changed:
                validate_document(candidate)
                verify_evidence(repo, candidate, cache=cache, live_id=request["deliveryId"])
                _finish_verification(repo,cache)
                return {**status_result(candidate,current_hash),'reviewProofCorrection':copy.deepcopy(record),'idempotent':True}
        elif command == "reconcile":
            from aim_quality.reconciliation import apply
            record, changed = apply(repo, candidate, request, cache)
            if not changed:
                validate_document(candidate)
                verify_evidence(repo, candidate, cache=cache)
                return {**status_result(candidate, current_hash), "reconciliation": copy.deepcopy(record), "idempotent": True}
        elif command == "relocate-bindings":
            from aim_quality.binding_relocation import relocate
            try:
                record, changed = relocate(candidate, request,
                    check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache),
                    bind_evidence=lambda refs: _refs(repo, refs, cache=cache), at=now())
            except ValueError as exc:
                raise StoryError(str(exc)) from exc
            if not changed:
                validate_document(candidate)
                verify_evidence(repo, candidate, cache=cache, live_id=request["deliveryId"])
                result = status_result(candidate, current_hash, delivery_id=request["deliveryId"])
                result.update(bindingRelocation=record, idempotent=True, executionGraph=response_graph(current_hash))
                _finish_verification(repo, cache)
                return result
        else:
            execution = _change(repo, candidate, command, request, cache=cache, capture_writes=True, host_meter=host_meter,
                                confirmed_stop=host_stop if worker_event else None)
        if worker_event and host_stop:
            delivery = _by_id(candidate, "deliveries", request["deliveryId"])
            receipt = next(r for r in reversed(delivery["activityReceipts"])
                           if r["activityId"] == request["activityId"] and r["attempt"] == request["attempt"])
            receipt["hostStop"] = host_stop
        if worker_event and command == 'core-review':
            # Assess and open only the reviewed checkpoint, under one CAS.
            delivery = _by_id(candidate, 'deliveries', request['deliveryId'])
            if delivery['coreReviews'][-1]['eligible']:
                _change(repo, candidate, 'expand-core',
                        {k:v for k,v in request.items() if k!='report'}, cache=cache)
        if command in {"cancel", "replace"}:
            # The retired delivery's failed/stale reports are history, not
            # active quality consumers. Keep evidence read stamps for the
            # decision/plan, but discover retained quality from the candidate.
            current = _verification_cache(candidate)
            cache.retained_paths = current.retained_paths
            cache.measurement_paths = current.measurement_paths
            cache.measurement_references = current.measurement_references
        if continuation_record is not None:
            continuation_record['at']=now()
            candidate.setdefault('continuationReceipts',[]).append(continuation_record)
        candidate["revision"] += 1
        candidate["updatedAt"] = now()
        validate_document(candidate)
        from aim_story_links import validate_links
        selected_delivery_id = _delivery_target(command, request)
        changed_links = [story for story in candidate['stories'] if story.get('corrects') and
                         (((command in {'plan', 'replace', 'approve', 'review', 'accept'} or prepares_acceptance) and
                           any(story['id'] in [item['id'] for item in delivery['stories']]
                               for delivery in candidate['deliveries'] if delivery['id'] == selected_delivery_id
                               and delivery['status'] != 'cancelled')) or
                          next((s.get('corrects') for s in document['stories'] if s['id'] == story['id']), None) != story['corrects'])]
        if changed_links:
            from aim_observations import load as load_observations
            observed, _ = load_observations(repo)
            validate_links(changed_links, candidate, observed)
        # Import and refinement touch only unreserved requirements. Their
        # immutable evidence still participates in the full ledger audit.
        live_id = "" if command in {"import", "refine", "move", "finish", "byob-pull", "byob-connected"} else selected_delivery_id
        if command not in ('move', 'finish'):
            verify_evidence(repo, candidate, cache=cache, live_id=live_id)
        # Derive the response before commit. A later evidence read failure must
        # never make a confirmed write look like a rejected operation.
        quality = quality_result(repo, candidate, cache=cache, delivery_id=selected_delivery_id) if command == "measure" else None
        payload = _encode_store(candidate)
        result = status_result(candidate, hashlib.sha256(payload).hexdigest(), quality=quality, delivery_id=selected_delivery_id)
        if execution:
            result['execution'] = execution
        if accepted_recheck is not None:
            result['acceptedRecheck'] = accepted_recheck
        if revision_commit is not None:
            result['acceptedRevision'] = revision_commit
        if continuation_record is not None:
            result.update(continuation=copy.deepcopy(continuation_record),idempotent=False)
        if command == "review":
            result["reviewContext"] = review_requirements(_by_id(candidate, "deliveries", request["deliveryId"]),repo=repo)
        if command == "reconcile":
            result["reconciliation"] = copy.deepcopy(record)
            result["idempotent"] = False
        if command == "relocate-bindings":
            result.update(bindingRelocation=record, idempotent=False)
        if command == 'execution-focus':
            result.update(executionFocus=record,idempotent=False)
        if command == 'repair-review':
            result.update(reviewProofCorrection=record,idempotent=False)
        if command in {"activity", "orchestrate", "relocate-bindings", "repair-review"}:
            result["executionGraph"] = response_graph(result["storeSha256"])
        _finish_verification(repo, cache)
        if command == 'accept' or prepares_acceptance:
            from aim_story_links import incoming_context, corrections_ready
            delivery = _by_id(candidate, 'deliveries', request['deliveryId'])
            incoming = incoming_context(repo, delivery['id'], [s['id'] for s in delivery['stories']])
            require(delivery.get('correctionContextSha256') == (digest(incoming) if incoming else None),
                    'Correction context changed before the original decision commit.')
            if resuming and incoming:
                require(corrections_ready(repo, delivery['id']), 'Revalidate the linked corrections before resuming.')
            if prepares_acceptance and approvals.human_decision(delivery, 'accept'):
                remaining = [s for s in delivery['stories']
                             if story_work.waiting(_by_id(candidate,'stories',s['id']))]
                if remaining:
                    result['deliveryQuestion'] = approvals.question(
                        delivery['id'], delivery, remaining, delivery['acceptanceSha256'])
        _commit_store(path, payload)
    # Return the confirmed committed snapshot. A failed follow-up read must not
    # turn a successful write into an ambiguous retry of the same operation.
    return result


def status_result(document, store_hash, *, quality=None, delivery_id=None):
    from aim_quality.skills import BUNDLE_ROOT
    next_steps = []
    operations = {"planned": "approve", "in_progress": "review", "review": "validate",
                  "validation": "acceptance", "acceptance": "accept", "blocked": "unblock"}
    assessed = {d["deliveryId"]: d for d in quality["deliveries"]} if quality else {}
    roles = {"approve": "tdo", "measure": "dev", "quality": "dev", "correct_or_decide": "dev",
             "review": "reviewer", "validate": "tdo", "acceptance": "tdo", "accept": "po", "unblock": "tdo",
             "rework_or_decide": "tdo", "core-checkpoint":"dev", "core-review":"reviewer", "expand-core":"dev", "activity":"dev", "continuation-context":"tdo"}
    for delivery in document["deliveries"]:
        if execution_active(document,delivery) and delivery["status"] in operations:
            operation = operations[delivery["status"]]
            assessment = assessed.get(delivery["id"])
            if delivery["status"] == "in_progress" and "qualityPlan" in delivery:
                operation = assessment["nextAction"] if assessment else "quality" if "coreVerification" in delivery else "measure"
            elif delivery["status"] in {"review", "validation"} and assessment and assessment["nextAction"] == "correct_or_decide":
                failed = any(r["state"] in {"failed", "stale", "mismatch"}
                             for r in assessment["goals"] + assessment["checks"])
                # First observations can still be supplied on this snapshot.
                # Replacing a recorded report requires supported rework.
                operation = "rework_or_decide" if failed or "qualityMeasurements" in delivery else "measure"
            if delivery['status']=='in_progress' and 'workflow' in delivery:
                from aim_quality.core_review import stage
                latest={r['activityId']:r for r in delivery.get('activityReceipts',[])}
                writers={a['id'] for a in delivery.get('executionPlan',{}).get('activities',[]) if a['kind']=='write'}
                running=next((r for identifier,r in latest.items() if identifier in writers and r['status']=='running'),None)
                operation=({'usable_core':'core-checkpoint','correct_core':'core-checkpoint',
                    'independent_core_review':'core-review','ready_to_expand':'expand-core','expansion':'activity'}.get(stage(delivery,running),'continuation-context')
                    if running else 'continuation-context')
            role = roles[operation]
            if operation == "measure" and delivery["status"] != "in_progress":
                role = "tdo"
            relative = f"references/role-skill-{role}.md"
            if not (BUNDLE_ROOT / relative).is_file():
                relative = f"docs/workflow/role-skill-{role}.md"
            next_steps.append({"deliveryId": delivery["id"], "operation": operation, "role": role,
                               "instructions": str(BUNDLE_ROOT / relative)})
    standalone = [s for s in document['stories'] if 'work' in s and s['status'] != 'done']
    if standalone:
        next_steps.append(dict(operation='board', storyIds=[s['id'] for s in standalone]))
    if not next_steps:
        next_steps.append({"operation": "plan" if any(item["status"] == "ready" for item in document["stories"]) else "refine"})
    from aim_quality.orchestration_runtime import summary
    from aim_quality.deferral import projection as deferred_projection
    from aim_quality.progress import project as progress_projection
    target = next((d for d in active_deliveries(document) if d["id"] == delivery_id), None)
    selected = next((step for step in next_steps if step.get("deliveryId") == delivery_id), None)
    if selected is not None:
        next_steps.sort(key=lambda step: step.get("deliveryId") != delivery_id)
    elif delivery_id:
        selected = dict(deliveryId=delivery_id, operation=None, reason="No active action for this delivery.")
    else:
        selected = (next_steps[0] if len(next_steps) == 1 else
                    dict(operation="continuation-context", reason="Match the request to one of the active Stories."))
    return {"progress":progress_projection(document,next_action=selected),"storeSha256": store_hash, "document": document, "nextStep": next_steps,
            "deferredDeliveries": deferred_projection(document),
            **({"orchestration": summary(document, target)} if "orchestration" in document else {}),
            **({"quality": quality} if quality is not None else {})}


def _graph_receipt(graph):
    """Keep eligibility, failure reasons and proof limits. Assignments live in graph."""
    activity_fields = {
        "id", "status", "reason", "kind", "role", "session", "attempt", "canRepairProof",
        "proofOnlyStale", "reassessmentRequired", "retryContextSha256", "nativeStartAllowed",
        "nativeBlocker", "modelSelection", "modelObservation", "liveness",
    }
    return {
        **{k: v for k, v in graph.items()
           if k not in {"activities", "stories", "edges", "orchestration", "goal", "title"}},
        "activities": [{k: v for k, v in a.items() if k in activity_fields}
                       for a in graph["activities"]],
    }


def delivery_delta(result, request):
    """Confirm a scoped change without repeating unrelated deliveries or campaigns."""
    target = request['deliveryId']
    receipt = compact_result(result, receipt=True, delivery_id=target)
    delta = {key: receipt[key] for key in ('storeSha256', 'document', 'quality', 'reviewContext',
                                         'deliveryQuestion', 'deliveryReminder') if key in receipt}
    delta.update(view='delta', authorityGranted=False,
                 nextStep=[s for s in receipt['nextStep'] if s.get('deliveryId') == target])
    if 'activityId' in request:
        delta['activity'] = next((item for item in receipt.get('executionGraph',{}).get('activities',[])
                                  if item['id'] == request['activityId']), None)
    return delta


def compact_result(result, *, receipt=False, delivery_id=None):
    """Derive an active view from a confirmed snapshot, without another read.

    This view is not a replacement ledger and never supplies mutation authority.
    When no delivery is active, show at most twenty next ready/draft Stories.
    """
    if "document" not in result:
        return result
    document = result["document"]
    if receipt:
        # The caller already has its request and the prior confirmed context.
        # Return new state/identities, not another copy of requirements or plans.
        if "continuation" in result:
            # A replay returns current next steps but confirms the original operation.
            delivery_id = result["continuation"]["deliveryId"] or delivery_id
        if delivery_id or "continuation" in result:
            selected = [d for d in document["deliveries"] if d["id"] == delivery_id]
        else:
            selected = [d for d in document["deliveries"] if execution_active(document,d)]
        deliveries = []
        for delivery in selected:
            entry = {k: delivery[k] for k in ("id", "status", "scopeSha256", "acceptanceSha256", "deliveryPolicy", "disposition") if k in delivery}
            entry["workflowCoverage"]="current_request_and_core" if "workflow" in delivery else "legacy_unassessed"
            if "productBindings" in delivery:
                entry["productBindingsSha256"] = digest(delivery["productBindings"])
            if "coreVerification" in delivery:
                entry["coreBindingsSha256"] = digest(delivery["coreVerification"]["productBindings"])
            deliveries.append(entry)
        confirmed = {k: document[k] for k in ("productBacklogVersion", "revision", "updatedAt")}
        confirmed["deliveries"] = deliveries
        return {"view": "receipt", "storeSha256": result["storeSha256"], "document": confirmed,
                "nextStep": result["nextStep"], "progress":result.get("progress"), **({"quality": result["quality"]} if "quality" in result else {}),
                **{key: result[key] for key in ("deliveryQuestion", "deliveryReminder", "acceptedRevision", "acceptedRecheck", "execution") if key in result},
                **({"reviewContext": result["reviewContext"]} if "reviewContext" in result else {}),
                **({"continuation":result["continuation"],"idempotent":result["idempotent"]} if "continuation" in result else {}),
                **({"executionGraph": result["executionGraph"]} if "executionGraph" in result else {}),
                **({"orchestration": result["orchestration"]} if "orchestration" in result else {}),
                **({"reconciliation": result["reconciliation"], "idempotent": result["idempotent"]} if "reconciliation" in result else {}),
                **({"bindingRelocation": result["bindingRelocation"], "idempotent": result["idempotent"]} if "bindingRelocation" in result else {}),
                **({"reviewProofCorrection": result["reviewProofCorrection"], "idempotent": result["idempotent"]} if "reviewProofCorrection" in result else {}),
                "deferredDeliveries":result.get("deferredDeliveries",[]),
                **({"executionFocus":result["executionFocus"],"idempotent":result["idempotent"]} if "executionFocus" in result else {})}
    active = active_deliveries(document)
    if "liveReadinessDeliveryId" in result:
        active = [d for d in document["deliveries"] if d["id"] == result["liveReadinessDeliveryId"]]
    selected = {s["id"] for d in active for s in d["stories"]}
    selected.update(s['id'] for s in document['stories'] if 'work' in s and s['status'] != 'done')
    visible = ([s for s in document["stories"] if s["id"] in selected] if selected else
               sorted((s for s in document["stories"] if s["status"] in {"draft", "ready"}),
                      key=lambda s: (s["priority"], s["id"]))[:20])
    epic_ids = {s["epicId"] for s in visible}
    epics = [e for e in document["epics"] if e["id"] in epic_ids]
    intent_ids = {e["intentId"] for e in epics}
    compact = {key: document[key] for key in ("productBacklogVersion", "revision", "updatedAt")}
    compact.update(intents=[i for i in document["intents"] if i["id"] in intent_ids],
                   epics=epics, stories=visible,
                   deliveries=[{**{k: v for k, v in d.items()
                                    if k not in {"stories", "epics", "intents", "reworkHistory", "criterionEvidence"}},
                                "storyIds": [s["id"] for s in d["stories"]],
                                **({"executionDeferred":True} if is_deferred(document, d) else {})} for d in active])
    return {**({"quality": result["quality"]} if "quality" in result else {}),
            **({"liveReadinessDeliveryId":result["liveReadinessDeliveryId"]} if "liveReadinessDeliveryId" in result else {}),
            **({"activityReport": result["activityReport"]} if "activityReport" in result else {}),
            "view": "active", "storeSha256": result["storeSha256"], "document": compact,
            **({"execution": result["execution"]} if "execution" in result else {}),
            "totals": {key: len(document[key]) for key in ("intents", "epics", "stories", "deliveries")},
            "nextStep": result["nextStep"], "progress":result.get("progress"), "deferredDeliveries":result.get("deferredDeliveries",[])}


def project_story_board(repo):
    from aim_quality.progress import activity_report
    result = {"version": 1, "configured": (Path(repo) / FILE).exists(), "valid": True,
              "columns": [{"id": key, "label": label} for key, label in COLUMNS],
              "structuralValid": False,
              "intents": [], "epics": [], "stories": [], "deliveries": [], "issues": []}
    try:
        cache = _EvidenceCache([])
        document, store_hash = load(repo, cache=cache)
        active = active_deliveries(document)
        graphs = [project_graph(repo, document, store_hash, identifier,
                               check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache))
                  for identifier in ([d["id"] for d in active] or [None])]
        _finish_verification(repo, cache)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result.update(valid=False, issues=[str(exc)])
        # A stale native review binding blocks gates but should still expose the
        # dependency that needs correction. Structural corruption stays closed.
        try:
            document, store_hash = load(repo, check_evidence=False)
            active = active_deliveries(document)
            graphs = []
            result["verifiedDeliveryIds"] = []
            # A stale sibling must not hide verified historical decisions
            # after the last deferred delivery has left the queue.
            if any(is_deferred(document, d) or
                   d.get('acceptance', {}).get('path', '').startswith(('.aim/accepted-revision-', '.aim/accepted-recheck-'))
                   for d in document['deliveries']):
                try:
                    verify_evidence(Path(repo).resolve(), document, live_id="")
                    result["immutableEvidenceValid"] = True
                except (OSError, ValueError, KeyError, TypeError):
                    result["immutableEvidenceValid"] = False
            for identifier in ([d["id"] for d in active] or [None]):
                graph = project_graph(repo, document, store_hash, identifier)
                failure = exc
                if len(active) > 1:
                    # Retry only the live checkout comparison per delivery.
                    # Every pass still checks the complete immutable ledger.
                    try:
                        verify_evidence(Path(repo).resolve(), document, live_id=identifier)
                        result["verifiedDeliveryIds"].append(identifier)
                        failure = None
                    except (OSError, ValueError, KeyError, TypeError) as error:
                        failure = error
                if failure is not None:
                    graph.update(readyIds=[], retryIds=[], recommendedIds=[], nativeEvidenceValid=False)
                    for activity in graph["activities"]:
                        if activity["status"] == "ready":
                            activity.update(status="blocked", reason="Native delivery evidence could not be verified.")
                        if "nativeStartAllowed" in activity:
                            activity.update(nativeStartAllowed=False, nativeBlocker=str(failure))
                    graph["summary"] = {state: sum(a["status"] == state for a in graph["activities"])
                                        for state in graph["summary"]}
                    graph["blockers"].append({"status": "blocked", "reason": str(failure)})
                graphs.append(graph)
        except (OSError, ValueError, KeyError, TypeError):
            return _project_observations(repo, result)
    result["structuralValid"] = True
    result.update(intents=document["intents"], epics=document["epics"], deliveries=document["deliveries"], storeSha256=store_hash)
    result["executionGraph"] = graphs[0]
    if len(graphs) > 1:
        result["nativeExecutionGraphs"] = graphs
    result["activityReport"] = activity_report(document, store_hash, graphs=graphs)
    return _project_readable_stories(repo, result, document)


def board_summary(repo, story_ids=()):
    """Read placement and handoff data without auditing delivery history."""
    from aim_quality.progress import activity_report
    from aim_observations import FILE as OBSERVATIONS
    document, token = _read_store(repo)
    index = _placement_index(document)
    items, owners = index
    selected = set(story_ids)
    require(len(selected) == len(story_ids), 'Duplicate Story IDs.')
    view = document
    if selected:
        require(selected <= items.keys(), 'Unknown native Story in selection.')
        relevant = {owners[sid]['id'] for sid in selected if sid in owners}
        view = dict(document, stories=[items[sid] for sid in selected],
                    deliveries=[d for d in document['deliveries'] if d['id'] in relevant])
    board = dict(storeSha256=token, valid=True, issues=[], stories=[],
                 columns=[dict(id=k, label=v) for k,v in COLUMNS],
                 activityReport=activity_report(view, token))
    _project_cards(repo, board, view, index=index, placement=True)
    if not selected and (Path(repo) / OBSERVATIONS).is_file():
        board.update(epics=list(document['epics']), deliveries=document['deliveries'])
        _include_observations(repo, board)
        board['issues'].extend(board['observations']['issues'])
    result = {key: board[key] for key in ('storeSha256', 'issues', 'columns')}
    result['view'] = 'placement'
    if selected and all(s.get('moveToken') for s in board['stories']):
        result['move'] = dict(storyIds=list(story_ids),
                              ifUnchanged={s['id']:s.pop('moveToken') for s in board['stories']})
    result['stories'] = [{k:s[k] for k in ('id','title','column','status','attention','deliveryIds','backlogSource',
        'work','canMove','moveToken','parked','waitingForOwner') if k in s and (k != 'work' or s['status'] != 'done')}
        for s in board['stories']]
    return result


def _project_cards(repo, result, document, *, index=None, placement=False):
    items, owners = index or _placement_index(document)
    conflicts = story_work.unreconciled(document)
    sources = {link["storyId"]: {k: link[k] for k in ("provider", "source", "key", "url", "connection", "origin") if k in link}
               for link in document.get("backlogLinks", [])}
    for story in sorted(document["stories"], key=lambda item: (item["priority"], item["id"])):
        owner = owners.get(story['id'], {})
        related = [owner] if owner else []
        evidence = []
        for delivery in ([] if placement else related):
            for record in delivery.get("criterionEvidence", []):
                if record["storyId"] == story["id"]:
                    evidence.extend({"label": record["criterionId"], "path": ref["path"],
                                     "url": "/api/evidence?path=" + quote(ref["path"], safe="")}
                                    for ref in record["evidence"])
        reconciliations = [] if placement else [r for r in document.get("reconciliations", []) if story["id"] in r["context"]["storyIds"]]
        for record in reconciliations:
            for key in ("decisionEvidence", "reviewRecord"):
                ref = record["request"][key]
                evidence.append({"label": "Present reconciliation: " + key, "path": ref["path"],
                                 "url": "/api/evidence?path=" + quote(ref["path"], safe="")})
        # The accepted native receipt resolves final owner assessment in the read
        # model without rewriting frozen prerequisite bytes or treating input as received.
        projected = copy.deepcopy(story)
        if story["id"] in sources:
            projected["backlogSource"] = sources[story["id"]]
        if story['status'] == 'done':
            for item in projected.get('prerequisites', []):
                if item.get('kind') == 'owner_assessment': item['resolved'] = True
        activity = result["activityReport"]["stories"].get(story["id"])
        if activity:
            projected["activity"] = activity
        conflict = story['id'] in conflicts
        movable = story_work.available(story, owner) and not conflict
        if movable:
            projected['moveToken'] = story_work.move_token(story, owner, items)
        waiting = story_work.waiting(story)
        attention = owner.get('reason') if owner.get('status') == 'blocked' and story['status'] != 'done' else None
        if conflict and not attention:
            attention = 'Reconcile changed requirements on the connected item.'
        if story['status'] == 'review' and story.get('work', {}).get('sources'):
            try:
                _refs(Path(repo), story['work']['sources'], product=True)
            except (OSError, ValueError):
                waiting = False
                projected['sourceStale'] = True
                attention = 'Reviewed sources changed. Check the affected result or accept the earlier reviewed result.'
        result["stories"].append({**projected, "column": story_work.column(projected),
                                  "canMove": movable,
                                  "parked": story.get("work", {}).get("column") == "backlog",
                                  "readOnly": not result["valid"] and not any(
                                      d["id"] in result.get("verifiedDeliveryIds", []) for d in related),
                                  "waitingForOwner": waiting,
                                  "ownerDecisionState": 'awaiting_owner' if waiting else
                                                        'approved' if story['status'] == 'done' else None,
                                  "deliveryIds": [item["id"] for item in related], "evidence": evidence,
                                  "reconciliationIds": [r["id"] for r in reconciliations],
                                  "attention": attention})


def _project_readable_stories(repo, result, document):
    from aim_quality.progress import project as progress_projection
    result["progress"]=progress_projection(document)
    if result.get('valid') and result.get('executionGraph') is not None:
        from aim_quality.continuation import prepare
        c=prepare(repo,document,result.get('storeSha256'),{},graph=lambda identifier:result['executionGraph'],
            quality=lambda d:_quality_assessment(repo,d,core_only=d['status']=='in_progress'))
        result['continuation']={k:c[k] for k in ('storeSha256','contextSha256','nextAction')}
        result['progress']=progress_projection(document,next_action=c['nextAction'])
    from aim_quality.deferral import projection as deferred_projection
    result.update(intents=document["intents"], epics=document["epics"],
        deferredDeliveries=deferred_projection(document),
        deliveries=[{**copy.deepcopy(d),'executionDeferred':is_deferred(document,d),
            'workflowCoverage':'current_request_and_core' if 'workflow' in d else 'legacy_unassessed',
            **({'currentReadiness':'not_asserted'} if is_deferred(document,d) else {})}
            for d in document['deliveries']])
    _project_cards(repo, result, document)
    from aim_quality.deferral import latest_event
    for delivery in result['deliveries']:
        if delivery.get('executionDeferred'):
            event = latest_event(document, delivery['id'])
            delivery['revision'] = approvals.revision_summary(repo, delivery, event)
        if (delivery.get('acceptance', {}).get('path', '').startswith('.aim/accepted-revision-')
                and (result['valid'] or result.get('immutableEvidenceValid'))):
            record = json.loads(read_evidence(repo, delivery['acceptance']['path']))
            delivery['acceptedRevision'] = approvals.verify_revision_record(document, delivery, record)
        if (delivery.get('acceptance', {}).get('path', '').startswith('.aim/accepted-recheck-')
                and (result['valid'] or result.get('immutableEvidenceValid'))):
            record = json.loads(read_evidence(repo, delivery['acceptance']['path']))
            delivery['acceptedRecheck'] = approvals.recheck_summary(record['scope'])
    return _project_observations(repo, result)


def _include_observations(repo, result):
    from aim_quality.progress import observation_activity
    from aim_observations import project
    observed = project(repo, result)
    result["observations"] = observed
    if observed["entries"]:
        current = next(entry for entry in observed["entries"] if entry["id"] == observed["currentId"])
        # A focus/display replacement is not an owner disposition. Keep every
        # unfinished obligation visible; the old scope, status and decisions stay
        # intact until a supported actual disposition exists.
        for story in result['stories']:
            replacements = [entry['graph']['deliveryId'] for entry in observed['entries']
                            if set(story.get('deliveryIds', [])).intersection(entry.get('replacesDeliveryIds', []))]
            if replacements and story['status'] != 'done':
                story['replacementDeliveryIds'] = replacements
        result["nativeExecutionGraph"] = result.get("executionGraph")
        result["observationGraphs"] = [entry["graph"] for entry in observed["entries"]]
        result["executionGraph"] = next(entry["graph"] for entry in observed["entries"]
                                        if entry["id"] == observed["currentId"])
        for entry in observed["entries"]:
            result["epics"].append(entry["epic"])
            for story in entry['stories']:
                activity = observation_activity(story, entry)
                if activity:
                    story["activity"] = activity
                story['column'] = story_work.column(story)
                story['historical'] = False
                story['previousDelivery'] = entry['id'] != observed['currentId']
            result["stories"].extend(entry["stories"])


def _project_observations(repo, result):
    from aim_story_links import annotate_board
    _include_observations(repo, result)
    annotate_board(repo, result)
    result["approvals"] = approvals.project(repo, result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("command", choices=(*COMMANDS, "board", "activity-status", "status", "approvals", "quality", "graph", "closure-preview", "review-record", "review-handoff", "reconciliation-context", "dispatch-check", "disposition-context", "model-budget-context", "execution-focus-context", "recheck-context", "request-record", "core-review-record", "continuation-context"))
    parser.add_argument("--input", default="-", help="JSON file, or - for stdin")
    parser.add_argument("--expected-sha256", help="Digest returned by the last successful read or write")
    parser.add_argument("--story-id", action="append", default=[], help="Read selected board cards and prepare a scoped move")
    parser.add_argument("--delivery-id", action="append", help="Select one delivery for graph, status or approvals")
    parser.add_argument("--candidate-commit", help="Exact reviewed Git commit for a deferred approval")
    parser.add_argument("--review-sha256", help="Recheck the selected approval's scope")
    parser.add_argument("--footer", action="store_true", help="Only the optional human acceptance reminder")
    parser.add_argument("--presented", action="append", help="Omit this already presented delivery from the footer")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--compact", action="store_true", help="Active status or mutation receipt including full graph when available")
    output.add_argument("--delta", action="store_true", help="Scoped delivery receipt. Read pulse for cross-activity scheduling.")
    output.add_argument("--receipt", action="store_true", help="Mutation receipt with activity status and eligibility, omitting full assignments")
    parser.add_argument("--save", action="store_true", help="review-record only: save an immutable version and return its evidence reference")
    args = parser.parse_args(argv)
    try:
        require(not args.delivery_id or len(args.delivery_id) == 1, "Select only one delivery.")
        args.delivery_id = args.delivery_id[0] if args.delivery_id else None
        require(args.delivery_id is None or args.command in {"graph", "status", "approvals", "activity-status"},
                "--delivery-id is only supported for graph, status, activity-status and approvals.")
        require(not args.footer or (args.command == "approvals" and args.delivery_id is None),
                "--footer is only for the approvals overview.")
        require(args.presented is None or args.footer, "--presented requires --footer.")
        require(args.candidate_commit is None or (args.command == 'approvals' and args.delivery_id),
                '--candidate-commit requires one approval selection.')
        require(args.review_sha256 is None or (args.command == "approvals" and args.delivery_id),
                "--review-sha256 requires one approval selection.")
        require(not args.save or args.command in {"review-record","review-handoff"}, "--save is only supported for review records.")
        require(not args.delta or args.command in {'approve','activity','orchestrate','measure','review','validate','acceptance'},
                '--delta needs a delivery mutation.')
        require(not args.receipt or args.command in COMMANDS, "--receipt requires a mutation.")
        require(not args.story_id or args.command == "board", "--story-id requires board.")
        if args.command == "board":
            result = board_summary(args.repo, args.story_id)
        elif args.command == "activity-status":
            from aim_quality.progress import activity_report
            document, store_hash = load(args.repo, check_evidence=False)
            if args.delivery_id:
                _by_id(document, "deliveries", args.delivery_id)
            result = activity_report(document, store_hash, args.delivery_id, repo=args.repo)
        elif args.command == "approvals":
            board = project_story_board(args.repo)
            result = board["approvals"]
            if args.footer:
                result = approvals.footer(result, args.presented or [])
            elif args.delivery_id is not None:
                result = approvals.select(result, args.delivery_id, args.review_sha256)
                if args.candidate_commit is not None:
                    document, sha = load(args.repo, check_evidence=False)
                    require(sha == board['storeSha256'], 'Approval changed during selection.')
                    scope = _checked_revision(args.repo, document, args.delivery_id, args.candidate_commit)
                    result['selected']['revision']['commit'] = args.candidate_commit
                    result.update(storeSha256=sha, revisionScopeSha256=digest(scope),
                                  operation='accept-revision', revisionScope=scope)
        elif args.command == "quality":
            document, _ = load(args.repo, check_evidence=False)
            result = quality_result(args.repo, document)
        elif args.command == "status" or (args.command == "graph" and args.delivery_id is not None):
            document, store_hash = load(args.repo, live_id=args.delivery_id)
            if args.delivery_id is not None:
                _by_id(document, "deliveries", args.delivery_id)
            if args.command == "graph":
                result = project_graph(args.repo, document, store_hash, args.delivery_id)
            else:
                from aim_quality.progress import activity_report
                result = status_result(document, store_hash, delivery_id=args.delivery_id)
                result["activityReport"] = activity_report(document, store_hash, args.delivery_id, repo=args.repo)
                if args.delivery_id is not None:
                    result["liveReadinessDeliveryId"] = args.delivery_id
                    result["nextStep"] = [s for s in result["nextStep"] if s.get("deliveryId") == args.delivery_id]
        elif args.command == "graph":
            board = project_story_board(args.repo)
            require("executionGraph" in board, "; ".join(board["issues"]) or "Execution graph unavailable.")
            if board.get("nativeExecutionGraphs"):
                result = dict(storeSha256=board["storeSha256"], executionGraphs=board["nativeExecutionGraphs"],
                              observationGraphs=board.get("observationGraphs", []))
            else:
                result = board["executionGraph"]
        else:
            optional = args.command == "continuation-context" and args.input == "-"
            if args.input != "-":
                raw = Path(args.input).read_bytes()
            else:
                raw = b"" if optional and sys.stdin.isatty() else sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
            require(len(raw) <= MAX_REQUEST_BYTES, "Request exceeds input size limit.")
            if optional and not raw.strip():
                raw = b"{}"
            def pairs(items):
                result = {}
                for key, value in items:
                    require(key not in result, "Review input has duplicate JSON keys.")
                    result[key] = value
                return result
            request = json.loads(raw, object_pairs_hook=pairs)
            if args.command == "request-record":
                from aim_quality.source_request import publish
                result=publish(args.repo,request)
            elif args.command == "continuation-context":
                document,store_hash=load(args.repo,check_evidence=False)
                from aim_quality.continuation import prepare
                cache=_verification_cache(document)
                result=prepare(args.repo,document,store_hash,request,
                    quality=lambda d:_quality_assessment(args.repo,d,core_only=d["status"]=="in_progress",cache=cache),
                    graph=lambda identifier:project_graph(args.repo,document,store_hash,identifier,
                        check_reference=lambda ref:_ref(args.repo,ref,product=True,cache=cache)))
                from aim_quality.progress import project as progress_projection
                result["progress"]=progress_projection(document,next_action=result["nextAction"])
                result["evidenceReadiness"]="checked_by_selected_mutation; context alone grants no readiness"
                _finish_verification(args.repo,cache)
                if result["nextAction"]["operation"] == "accept":
                    # A continuation can be the first response after an interruption.
                    # Ask only about the same verified result, outside the mutation context.
                    board = project_story_board(args.repo)
                    if board.get("storeSha256") == store_hash:
                        for item in board["approvals"]["deliveries"]:
                            if item["deliveryId"] == result["context"]["deliveryId"] and item["operation"] == "accept":
                                result["deliveryQuestion"] = item["deliveryQuestion"]
                                break
                assignment = result["context"].get("assignment")
                if assignment:
                    from aim_quality.focus import delivery_advice
                    result["advice"] = delivery_advice(args.repo, assignment["paths"], role=assignment["role"])
            elif args.command == "core-review-record":
                document,store_hash=load(args.repo,live_id=request["deliveryId"])
                require(store_hash==args.expected_sha256,'Stale core assessment digest.')
                from aim_quality.core_review import format_report
                record=format_report(args.repo,_by_id(document,'deliveries',request.get('deliveryId')),request)
                result=save_review_record(args.repo,record)
            elif args.command == "recheck-context":
                from aim_quality.deferral import latest_event
                fields(request, ('deliveryId', 'recheck', 'review', 'originalRequest'))
                document, store_hash = load(args.repo, check_evidence=False)
                delivery = _by_id(document, 'deliveries', request['deliveryId'])
                cache = _verification_cache(document)
                verify_evidence(args.repo, document, cache=cache, live_id=delivery['id'])
                scope = _recheck_scope(args.repo, document, delivery, latest_event(document, delivery['id']),
                                       request['recheck'], request['review'], request['originalRequest'],
                                       cache, check_git=True)
                _finish_verification(args.repo, cache)
                result = dict(storeSha256=store_hash, scope=scope, scopeSha256=digest(scope), readOnly=True)
            elif args.command == "execution-focus-context":
                fields(request,("deliveryId","action","originalRequest"))
                document,store_hash=load(args.repo,check_evidence=False)
                from aim_quality.deferral import context
                cache=_EvidenceCache(())
                _request_source(args.repo,request['originalRequest'],cache=cache)
                c=context(document,_by_id(document,"deliveries",request["deliveryId"]),request["action"],request["originalRequest"])
                _finish_verification(args.repo,cache)
                result={"storeSha256":store_hash,"context":c,"contextSha256":digest(c)}
            elif args.command == "model-budget-context":
                result = model_budget_context(args.repo, request)
            elif args.command == "disposition-context":
                result = disposition_context(args.repo, request)
            elif args.command == "reconciliation-context":
                result = reconciliation_context(args.repo, request)
            elif args.command == "dispatch-check":
                result = dispatch_check(args.repo, request, args.expected_sha256)
            elif args.command in {"review-record","review-handoff"}:
                result = review_record(args.repo, request, args.expected_sha256,handoff=args.command=='review-handoff')
                if args.save or args.command=='review-handoff':
                    result = save_review_record(args.repo, result)
            elif args.command == "closure-preview":
                result = closure_preview(args.repo, request)
            else:
                require(not args.delta or args.command != 'orchestrate' or request.get('action') == 'activate',
                        '--delta supports activation only. Preserve the full campaign response for decisions.')
                result = execute(args.repo, args.command, request, args.expected_sha256, brief_graph=args.receipt or args.delta)
                if args.command != 'move':
                    approvals.receipt_reminder(args.repo, args.command, request, result, project_story_board)
        if args.command in ('move','finish'):
            result = dict(storeSha256=result['storeSha256'], revision=result['document']['revision'],
                          stories=[dict(id=s['id'], column=s['work']['column'], status=s['status'])
                                   for s in result['document']['stories'] if s['id'] in request['storyIds']])
        if args.delta:
            print(json.dumps(delivery_delta(result, request), ensure_ascii=False, separators=(",", ":")))
        elif (args.compact or args.receipt) and args.command not in ('board','move','finish'):
            target = None
            if args.command == "continue":
                # Older plan receipts predate recording the new delivery ID.
                if result["continuation"]["action"] == "plan":
                    target = request["input"].get("id")
            elif args.command in COMMANDS:
                target = _delivery_target(args.command, request)
            result = compact_result(result, receipt=args.command in COMMANDS, delivery_id=target)
            print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(json.dumps({"error": str(exc), "committed": False, **getattr(exc, "details", {})}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
