# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/graph.py
"""Bounded delivery activities derived from the native ledger and local proof.

Receipts are observations, not authenticated agent identities or gate decisions.
Dependency snapshots fence an attempt even after a prerequisite is rerun.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import stat
import unicodedata
from functools import lru_cache
from pathlib import Path
from .binding_relocation import effective_bindings, validate_records as validate_relocations

from .delegation import check_delegation, _overlap, _scope
from .files import read_evidence
from .skills import BASE_SKILLS, role_skill_issues
from . import model_pool
from .review_proof import effective_evidence, validate_records as validate_review_proofs, read_handoff, is_review_task
from .deferral import active_deliveries, is_deferred
from .story_work import earlier_writers

ROLES = set(BASE_SKILLS)
STATES = ("pending", "ready", "running", "completed", "failed", "stale", "blocked")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(item, required, optional=()):
    _require(isinstance(item, dict), "Activity data must be an object.")
    _require(set(required) <= set(item) <= set(required) | set(optional),
             "Activity data has missing or unsupported fields.")


def _text(value, label, maximum=240):
    _require(isinstance(value, str) and bool(value.strip()) and len(value) <= maximum,
             f"{label} must be bounded nonempty text.")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()


def validate_execution_plan(plan, stories, repo=None):
    """Require the same bounded ownership DAG plus explicit product assignments."""
    _fields(plan, ("version", "delegationAllowed", "maxWorkers", "activities"), ("parallelBenefit", "orchestration", "modelPool"))
    if 'modelPool' in plan:
        _require('orchestration' in plan, 'Approved model pools require Native coordinator bindings.')
        model_pool.validate_pool(plan['modelPool'])
    if "parallelBenefit" in plan:
        _text(plan["parallelBenefit"], "Parallel benefit", 2000)
    assessed = check_delegation({k: v for k, v in plan.items() if k not in {"orchestration", "modelPool"}})
    _require(assessed["valid"], "Execution plan has incomplete review dependencies.")
    selected = {s["id"] for s in stories}
    for item in plan["activities"]:
        _fields(item, ("id", "title", "kind", "role", "storyIds", "paths", "dependsOn"), ("skills",))
        _text(item["title"], "Activity title")
        _require(item["role"] in ROLES, "Activity role must be po, tdo, dev or reviewer.")
        ids = item["storyIds"]
        _require(isinstance(ids, list) and 1 <= len(ids)
                 and all(isinstance(x, str) for x in ids) and len(ids) == len(set(ids))
                 and set(ids) <= selected, "Activity Story links must name selected Stories exactly once.")
        skills = item.get("skills", [])
        _require(isinstance(skills, list)
                 and all(isinstance(x, str) and len(x) <= 128
                         and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", x) for x in skills)
                 and len(skills) == len(set(skills)), "Activity skills must contain bounded actual skill IDs.")
    if repo is not None and any(a.get("skills") for a in plan["activities"]):
        available = {role: {identifier} for role, identifier in BASE_SKILLS.items()}
        profile = Path(repo) / "aim.roles.yaml"
        if profile.exists() or profile.is_symlink():
            from aim_installer.yaml_lite import loads
            data = loads(read_evidence(Path(repo), "aim.roles.yaml").decode("utf-8"))
            roles = data.get("aimProjectRoles", {}).get("roles", {})
            issues = role_skill_issues(Path(repo), data)
            for role in ROLES:
                for binding in roles.get(role, {}).get("skills", []):
                    if (binding.get("status") in {"available", "verified"}
                            and not any(issue.startswith(role + ":") and str(binding.get("id")) in issue for issue in issues)):
                        available[role].add(binding.get("id"))
        for item in plan["activities"]:
            _require(set(item.get("skills", [])) <= available[item["role"]],
                     "Activity names an unavailable or unbound skill ID for its role.")
    return assessed


def _retry_context(delivery, activity_id, records=None):
    """A completed correction ends the failure streak; session changes do not."""
    history = delivery.get('activityReceipts', []) if records is None else records
    attempts = [r for r in history if r['activityId'] == activity_id]
    task = next(a for a in delivery['executionPlan']['activities'] if a['id'] == activity_id)
    latest = {r['activityId']: r for r in history}
    prerequisites = {ident: latest.get(ident) for ident in task['dependsOn']}
    failures = 0
    for record in attempts:
        if record['status'] == 'completed':
            failures = 0
        elif record['status'] == 'failed':
            failures += 1
    return dict(required=failures >= 2, failures=failures,
                contextSha256=_digest(dict(scopeSha256=delivery['scopeSha256'],
                                          activityId=activity_id, attempts=attempts,
                                          prerequisites=prerequisites,
                                          failedWork=[r for r in history if r['status'] == 'failed'])))


def _validate_reassessment(value, context):
    _fields(value, ('contextSha256', 'decision', 'userOutcome', 'resources', 'alternatives', 'boundary'))
    _require(value['contextSha256'] == context['contextSha256'],
             'Diagnostic reassessment context changed; use current attempts and cumulative consequences.')
    _require(value['decision'] in {'continue_bounded', 'owner_decision', 'independent_work'},
             'Invalid diagnostic reassessment decision.')
    for key in ('userOutcome', 'resources', 'alternatives', 'boundary'):
        _text(value[key], 'Reassessment ' + key, 2000)


def validate_activity_receipts(delivery):
    revision = delivery.get('activityReworkRevision', 0)
    _require(type(revision) is int and 0 <= revision <= len(delivery.get('reworkHistory', [])),
             'Invalid activity rework revision.')
    if 'activityReworkRevision' in delivery:
        _require(revision > 0 and revision == len(delivery.get('reworkHistory', [])),
                 'Activity rework revision must name the current rework history.')
    records = delivery.get("activityReceipts", [])
    model_pool.validate_receipts(delivery)
    _require("executionPlan" in delivery or not records, "Activity receipts require an execution plan.")
    validate_relocations(delivery)
    validate_review_proofs(delivery)
    if not records:
        return
    tasks = {a["id"]: a for a in delivery["executionPlan"]["activities"]}
    counters = {}
    latest = {}
    for index, record in enumerate(records):
        identifier = record["activityId"]
        activation = delivery.get('orchestrationActivation', {})
        if 'hostExecution' in activation and index >= activation.get('hostFrom',0):
            _require('hostRun' in record, 'Missing host reservation for this activation.')
        _require('hostReturn' not in record or 'hostRun' in record, 'Orphan host return.')
        if 'hostRun' in record:
            from .host_execution import validate_run
            validate_run(delivery, record)
        if "hostStop" in record:
            _require(record["status"] == "failed", "Host stops require a failed outcome.")
        if "heartbeat" in record:
            from .progress import timestamp
            signal = record["heartbeat"]
            start, observed = timestamp(record["at"]), timestamp(signal["observedAt"])
            _require(start and observed and start <= observed and
                     ("agentId" not in signal or signal["source"] == "host"),
                     "Invalid activity heartbeat.")
        generation = record.get('reworkRevision', 0)
        _require(type(generation) is int and 0 <= generation <= revision,
                 'Activity receipt has an invalid rework revision.')
        if 'reassessment' in record:
            _require(index > 0, 'Reassessment requires prior activity history.')
            _validate_reassessment(record['reassessment'], _retry_context(delivery, identifier, records[:index]))
            _require(record['reassessment']['decision'] == 'continue_bounded',
                     'Only a bounded continuation can have an activity attempt.')
        _require(identifier in tasks, "Receipt refers to an unknown activity.")
        counters[identifier] = counters.get(identifier, 0) + 1
        _require(record["attempt"] == counters[identifier],
                 "Activity attempts must be sequential.")
        _require(record["scopeSha256"] == delivery["scopeSha256"], "Activity receipt scope mismatch.")
        deps = record["dependencies"]
        _require(len(deps) == len(tasks[identifier]["dependsOn"])
                 and {d["activityId"] for d in deps} == set(tasks[identifier]["dependsOn"]),
                 "Activity receipt dependencies do not match the approved plan.")
        for dep in deps:
            prior = latest.get(dep["activityId"])
            _require(prior is not None and prior["status"] == "completed"
                     and prior.get('reworkRevision', 0) == generation
                     and prior["attempt"] == dep["attempt"] and _digest(prior) == dep["receiptSha256"],
                     "Activity dependency snapshot was not a completed receipt at start.")
        if record["status"] == "completed":
            _require(bool(record.get("sourceBindings")) and bool(record.get("evidence")),
                     "Completed activities require source and evidence bindings.")
            _source_scope(tasks[identifier], [ref["path"] for ref in record["sourceBindings"]])
        elif record["status"] == "failed":
            _text(record.get("reason"), "Activity failure reason", 2000)
        latest[identifier] = record


def _source_scope(task, paths):
    _require(isinstance(paths, list) and 1 <= len(paths)
             and all(isinstance(p, str) for p in paths) and len(paths) == len(set(paths)),
             "Supply one or more unique activity source paths.")
    for path in paths:
        _scope(path)
        _require(any(path == scope or path.startswith(scope + "/") for scope in task["paths"]),
                 "Activity source binding is outside its approved ownership paths.")


def _conflict(first, second):
    return "write" in {first["kind"], second["kind"]} and any(
        _overlap(a, b) for a in first["paths"] for b in second["paths"])


def _native_conflict(delivery, task, occupied, path_key):
    delivery_id = delivery["id"]
    # A stale projection cannot stop an actual host session. Only the recorded
    # outcome releases its Story, even if another writer requests different files.
    for other in occupied:
        if task["kind"] == other["kind"] == "write":
            shared = set(task["storyIds"]).intersection(other["storyIds"])
            # Historical custom graphs could explicitly split a Story into
            # disjoint activities. Preserve that frozen allocation only.
            if shared and ('workflow' in delivery or task['id'] == other['id']):
                return (f'{delivery_id} ({other["id"]}) has a running writer for {min(shared)}. '
                        'Reconcile that attempt before starting another writer.')
    return _collision(task, [(delivery_id, other) for other in occupied], path_key, dispatch=True)


def _claims(delivery, *, dispatch=True):
    """Only actual running assignments and current product snapshots own paths."""
    tasks = {a["id"]: a for a in delivery.get("executionPlan", {}).get("activities", [])}
    latest = {r["activityId"]: r for r in delivery.get("activityReceipts", [])}
    if dispatch:
        for receipt in earlier_writers(delivery):
            yield tasks[receipt["activityId"]]
    protected = {ref["path"] for ref in delivery.get("productBindings", [])}
    for identifier, receipt in latest.items():
        if receipt["status"] == "running":
            # A pause or stale projection cannot stop a worker on the host.
            yield tasks[identifier]
        elif (receipt["status"] == "completed" and
              receipt.get("reworkRevision", 0) == delivery.get("activityReworkRevision", 0)):
            protected.update(ref["path"] for ref in effective_bindings(delivery, receipt))
    if protected:
        yield dict(kind="read", paths=sorted(protected), id="current product")


def _other_claims(active, delivery, *, dispatch=True):
    return [(other["id"], claim) for other in active if other["id"] != delivery["id"]
            for claim in _claims(other, dispatch=dispatch)]


def _path_key(repo):
    """Compare actual checkout aliases without folding distinct Linux names."""
    root = Path(repo)
    try:
        insensitive = (root / ".aim").samefile(root / ".AIM")
    except OSError:
        insensitive = False

    @lru_cache(maxsize=4096)
    def key(path):
        name = unicodedata.normalize("NFC", path).casefold() if insensitive else path
        current = root
        for part in Path(path).parts:
            current = current / part
            try:
                info = current.lstat()
            except OSError:
                return name, None, False
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
                return name, None, True
        return name, (info.st_dev, info.st_ino), False
    return key


def _collision(task, claims, key=None, *, dispatch=False):
    if dispatch:
        for requested in task["paths"]:
            if key(requested)[2]:
                return f"Ownership path {requested} traverses a link. Use the actual project path before dispatch."
    for identifier, claim in claims:
        if "write" not in {task["kind"], claim["kind"]}:
            continue
        for path in claim["paths"]:
            for requested in task["paths"]:
                if key is None:
                    overlap = _overlap(requested, path)
                else:
                    a, first, _ = key(requested)
                    b, second, _ = key(path)
                    overlap = _overlap(a, b) or (first is not None and first == second)
                if overlap:
                    return (f'{identifier} ({claim["id"]}) holds {path}. Coordinate or isolate the overlapping '
                            f'change to {requested}, or sequence that activity. Independent work can continue.')
    return None


def validate_parallel_work(document, *, repo=None):
    active = active_deliveries(document)
    if len(active) > 1:
        key = _path_key(repo) if repo is not None else None
        for delivery in active:
            # Keep old ledgers readable. Additional unresolved writers fence new dispatch.
            claims = _other_claims(active, delivery, dispatch=False)
            for task in _claims(delivery, dispatch=False):
                reason = _collision(task, claims, key)
                _require(not reason, reason)


def _fresh(repo, refs, cache, check_reference=None):
    for ref in refs:
        path = ref["path"]
        if check_reference is not None:
            try:
                check_reference(ref)
            except (OSError, ValueError):
                return False
            continue
        if path not in cache:
            try:
                cache[path] = hashlib.sha256(read_evidence(Path(repo), path)).hexdigest()
            except (OSError, ValueError):
                cache[path] = None
        if cache[path] != ref["sha256"]:
            return False
    return True


def _assignment(delivery, task, receipt, original_request, retry, reassessment_required):
    identifier = task["id"]
    selected_stories = [s for s in delivery["stories"] if s["id"] in task["storyIds"]]
    checks = [check for check in delivery.get("qualityPlan", {}).get("checks", [])
              if not check.get("criteria") or any(
                  criterion.split("/", 1)[0] in task["storyIds"] for criterion in check["criteria"])]
    assignment = dict(deliveryId=delivery["id"], scopeSha256=delivery["scopeSha256"],
                      activityId=identifier, title=task["title"], goal=delivery["goal"],
                      role=task["role"], skills=list(task.get("skills", [])),
                      skillsToResolve=list(task.get("skills", [])), skillAvailabilityVerified=False,
                      storyIds=list(task["storyIds"]), paths=list(task["paths"]), dependsOn=list(task["dependsOn"]),
                      stories=copy.deepcopy(selected_stories), checks=copy.deepcopy(checks),
                      intents=copy.deepcopy(delivery["intents"]), epics=copy.deepcopy(delivery["epics"]),
                      planEvidence=copy.deepcopy(delivery["planEvidence"]),
                      sharedRequirements=copy.deepcopy(delivery.get("qualityPlan", {}).get("sharedRequirements", [])),
                      boundary="Work only in these approved paths; record actual session, attempt and proof. Activity completion does not advance native gates.")
    plan = delivery.get("qualityPlan", {})
    if plan.get("projectChecks", {}).get("rules"):
        assignment["projectChecks"] = copy.deepcopy(plan["projectChecks"]["rules"])
        if "projectExclusions" in plan:
            assignment["projectExclusions"] = copy.deepcopy(plan["projectExclusions"])
    entry = plan.get("reviewPolicy", {}).get("coldStart")
    if entry and task["kind"] == "review":
        assignment["coldStart"] = entry
    if 'requestContext' in delivery:
        assignment['requestContext']=copy.deepcopy(delivery['requestContext'])
        assignment['originalRequest'] = copy.deepcopy(original_request)
        from .core_review import stage
        assignment['stage'] = stage(delivery, receipt) if task['kind'] == 'write' else 'assigned_work'
        if assignment['stage']=='usable_core':
            assignment['boundary']+=' Deliver only the smallest usable core, publish core-checkpoint and obtain independent core-review before expand-core. This is the same attempt, not a new owner gate.'
    if reassessment_required:
        assignment['diagnosticReassessment'] = dict(contextSha256=retry['contextSha256'],
            instruction='Relate this technical goal to the approved user outcome; assess cumulative spent/unknown resources across sessions, uncertainty, alternatives and one bounded next action. Preserve quality and actual authority. Use an existing owner/block decision if a tradeoff needs it; independent ready work can continue.')
    return assignment


def _project_native(repo, document, delivery, result, check_reference):
    """Check every start independently, sharing only this projection's assignment data."""
    from .orchestration_runtime import assessment, campaigns, check_activity, summary

    contract = delivery["executionPlan"]["orchestration"]
    nodes = {node["id"]: node for node in contract["nodes"]}
    by_outcome = {campaign["outcomeId"]: campaign for campaign in campaigns(document)}
    priority = document.get("orchestration", {}).get("ownerPriority", [])
    actor = delivery.get("orchestrationActivation", {}).get("coordinatorSession")
    result["orchestration"] = summary(document, delivery)
    assessments = {}
    running = {r["activityId"]: r["attempt"] for r in delivery.get("activityReceipts", [])
               if r["status"] == "running"}
    active_actions = {a["activityId"]: a["actionKey"] for c in by_outcome.values() for a in c["attempts"]
                      if a["deliveryId"] == delivery["id"] and running.get(a["activityId"]) == a["attempt"]}

    def check_native_ref(ref):
        if check_reference:
            check_reference(ref)
        elif hashlib.sha256(read_evidence(Path(repo), ref["path"])).hexdigest() != ref["sha256"]:
            raise ValueError("Native source/evidence changed.")

    for item in result["activities"]:
        native = nodes[item["id"]]
        relevant = [by_outcome[key] for key in native["outcomeIds"] if key in by_outcome]
        decisions = [c["decisions"][-1] for c in relevant if c["decisions"]]
        action = decisions[-1]["actionKey"] if decisions else item["id"]
        assignment = item["assignment"]
        if assignment is not None:
            for campaign in relevant:
                key = campaign["outcomeId"]
                if key not in assessments:
                    assessments[key] = assessment(campaign, check_native_ref, owner_priority=priority, document=document)
            if item['id'] in running:
                from .sizing import assignment_packages
                receipt = next(r for r in reversed(delivery['activityReceipts']) if r['activityId']==item['id'])
                packages = assignment_packages(delivery, receipt)
                if packages:
                    assignment['workPackages'] = packages
            assignment.update(
                nativeContract=dict(origin=copy.deepcopy(contract["origin"]),
                                    **{k: copy.deepcopy(native[k]) for k in
                                       ("outcomeIds", "inputs", "outputs", "proofExpectations", "behaviorCases", "together")
                                       if k in native}),
                coordinatorSession=actor, ownerPriority=copy.deepcopy(priority),
                actionKey=active_actions.get(item["id"], action),
                campaigns=[copy.deepcopy(assessments[c["outcomeId"]]) for c in relevant],
            )
        try:
            check_activity(document, delivery, dict(activityId=item["id"], coordinatorSession=actor,
                                                    actionKey=action), check_reference=check_native_ref)
            item["nativeStartAllowed"] = True
        except (ValueError, OSError) as exc:
            item.update(nativeStartAllowed=False, nativeBlocker=str(exc))
            if item["status"] == "ready":
                item.update(status="blocked", reason=str(exc))
            result["blockers"].append(dict(activityId=item["id"], status="blocked", reason=str(exc)))

    allowed = {a["id"] for a in result["activities"] if a["nativeStartAllowed"]}
    for key in ("readyIds", "retryIds"):
        result[key] = [identifier for identifier in result[key] if identifier in allowed]


def project_graph(repo, document, store_hash, delivery_id=None, *, check_reference=None,
                  include_assignments=True):
    """Project all nodes without writes, command execution, launches or acceptance."""
    active = active_deliveries(document)
    _require(delivery_id or len(active) <= 1, "Select a deliveryId to inspect one of the active graphs.")
    delivery = (next((d for d in document["deliveries"] if d["id"] == delivery_id), None)
                if delivery_id else active[0] if active else
                next((d for d in reversed(document["deliveries"]) if is_deferred(document,d)), None) or
                next((d for d in reversed(document["deliveries"]) if d["status"] == "accepted"), None))
    result = dict(version=1, available=delivery is not None, configured=False,
                  deliveryId=None, title="Delivery graph", goal="", scopeSha256=None,
                  storeSha256=store_hash, phase=None, activities=[], edges=[], readyIds=[],
                  retryIds=[], recommendedIds=[], runningIds=[], blockers=[], summary={}, stories=[])
    if delivery is None:
        result["blockers"] = ["No delivery is selected."]
        return result
    result.update(deliveryId=delivery["id"], title=delivery["title"], goal=delivery["goal"],
                  scopeSha256=delivery["scopeSha256"], phase=delivery["status"],
                  historical=delivery["status"] in {"accepted", "cancelled", "completed"} or is_deferred(document,delivery),
                  executionDeferred=is_deferred(document,delivery),
                  stories=copy.deepcopy(delivery["stories"]) if include_assignments else [])
    if delivery['status'] == 'completed':
        return result
    if is_deferred(document,delivery):
        result.update(configured="executionPlan" in delivery,executionDeferred=True,
            currentReadiness="not_asserted",blockers=[dict(status="awaiting_owner",
            reason="Execution is deferred; the original owner decision remains pending. Current readiness is not asserted.")])
        return result
    if "executionPlan" not in delivery:
        return _lifecycle(result, delivery)
    from .source_request import read_context
    original_request = read_context(repo, delivery)
    plan = delivery["executionPlan"]
    result["configured"] = True
    result["identityVerified"] = False
    result["reviewIdentityVerified"] = False
    result["speedupVerified"] = False
    tasks = {a["id"]: a for a in plan["activities"]}
    receipts = {r["activityId"]: r for r in delivery.get("activityReceipts", [])}
    nodes, cache = {}, {}
    invalid_receipts = set()
    approved = delivery["status"] == "in_progress" and delivery.get("approval", {}).get("scopeSha256") == delivery["scopeSha256"]
    def node(identifier):
        if identifier in nodes:
            return nodes[identifier]
        task, receipt = tasks[identifier], receipts.get(identifier)
        dependencies = [nodes[dep] for dep in task["dependsOn"]]
        status, reason = "pending", "Waiting for prerequisite activities."
        obsolete = any(dep["status"] == "stale" for dep in dependencies)
        if receipt:
            old_round = receipt.get('reworkRevision', 0) != delivery.get('activityReworkRevision', 0)
            snapshot = {d["activityId"]: d for d in receipt["dependencies"]}
            changed = any(dep not in receipts or snapshot[dep]["attempt"] != receipts[dep]["attempt"]
                          or snapshot[dep]["receiptSha256"] != _digest(receipts[dep])
                          for dep in task["dependsOn"])
            stale_bytes = receipt["status"] == "completed" and not _fresh(
                repo, effective_bindings(delivery, receipt) + effective_evidence(delivery, receipt), cache, check_reference)
            if old_round or changed or stale_bytes or receipt["status"] != "completed":
                invalid_receipts.add(identifier)
            obsolete = obsolete or old_round or changed or stale_bytes or any(dep["status"] != "completed" for dep in dependencies)
            status, reason = receipt["status"], receipt.get("reason", "Recorded activity receipt.")
        proof_only_stale = False
        if obsolete:
            status, reason = "stale", "Source, proof or prerequisite receipt changed; resolve stale prerequisite proof or start a fresh attempt for changed work."
            if (is_review_task(task) and receipt and receipt['status'] == 'completed'
                    and receipt.get('reworkRevision',0) == delivery.get('activityReworkRevision',0)
                    and not changed and all(dep['status'] == 'completed' for dep in dependencies)
                    and _fresh(repo,effective_bindings(delivery,receipt),cache,check_reference)):
                proof_only_stale = True
                reason = 'Review proof changed on unchanged product and prerequisites. Read continuation-context for the next eligible action.'
            elif task["kind"] == "read" and receipt and receipt["status"] == "completed":
                reason = "Historical read input or proof changed. Use relocate-bindings for verified identical baseline inputs, or a fresh assessment for changed content/proof."
            if receipt and receipt.get('reworkRevision', 0) != delivery.get('activityReworkRevision', 0):
                reason = 'A new rework round requires a fresh activity attempt; earlier receipts remain history.'
        elif not receipt:
            if any(dep["status"] in {"failed", "blocked"} for dep in dependencies):
                status, reason = "blocked", "A prerequisite failed or is blocked."
            elif all(dep["status"] == "completed" for dep in dependencies):
                status, reason = "ready", "Prerequisites have current completion evidence."
        if status in {"ready", "pending"} and not approved:
            status, reason = "blocked", "Activity starts require an approved delivery in progress."
        if delivery["status"] == "cancelled":
            status = receipt["status"] if receipt else "blocked"
            reason = "Cancelled delivery; recorded activity is historical and cannot resume."
        retry = _retry_context(delivery, identifier)
        reassessment_required = status in {'failed', 'stale'} and retry['required'] and 'orchestration' not in plan
        if reassessment_required:
            reason += ' Repeated diagnosis requires benefit/cumulative-resource reassessment before another attempt.'
        current = receipt if receipt and (receipt["status"] == "running" or status == "completed") else None
        assignment = (_assignment(delivery, task, current, original_request, retry, reassessment_required)
                      if include_assignments else None)
        value = {**copy.deepcopy(task), "skills": task.get("skills", []), "status": status,
                 **({"proofOnlyStale": True} if proof_only_stale else {}),
                 "reassessmentRequired": reassessment_required,
                 "retryContextSha256": retry['contextSha256'], "diagnosticFailures": retry['failures'],
                 "reason": reason, "evidence": effective_evidence(delivery, receipt) if receipt else [],
                 "session": receipt["session"] if receipt else None,
                 "attempt": receipt["attempt"] if receipt else None,
                 "sourceBindings": effective_bindings(delivery, receipt) if receipt else [],
                 **({"originalSourceBindings": copy.deepcopy(receipt["sourceBindings"]),
                     "bindingRelocationIds": [r["requestSha256"] for r in delivery.get("bindingRelocations", [])
                                              if r["activityId"] == identifier and r["attempt"] == receipt["attempt"]]}
                    if receipt and any(r["activityId"] == identifier and r["attempt"] == receipt["attempt"]
                                       for r in delivery.get("bindingRelocations", [])) else {}),
                 "layer": max((dep["layer"] + 1 for dep in dependencies), default=0),
                 "assignment": assignment}
        if receipt and receipt["status"] == "running" and not result["historical"]:
            from .progress import liveness
            value["liveness"] = liveness(receipt, delivery=delivery)
        nodes[identifier] = value
        return value
    from graphlib import TopologicalSorter, CycleError
    _require(all(dep in tasks for task in tasks.values() for dep in task['dependsOn']),
             'Unknown activity dependency.')
    try:
        order = list(TopologicalSorter({key: task['dependsOn'] for key, task in tasks.items()}).static_order())
    except CycleError as exc:
        raise ValueError('Activity dependency cycle.') from exc
    for identifier in order:
        node(identifier)
    # A proof correction can revive downstream completions bound to this same
    # receipt. It cannot repair another receipt's own bytes, status or inputs.
    if len(invalid_receipts) == 1:
        target = next(iter(invalid_receipts))
        if nodes[target].get('proofOnlyStale') and delivery.get('orchestrationActivation') and not any(
                r['status'] == 'running' for r in delivery['activityReceipts']):
            descendants = set()
            if tasks[target]['kind'] == 'read':
                for identifier in order:
                    if any(dep == target or dep in descendants for dep in tasks[identifier]['dependsOn']):
                        descendants.add(identifier)
            if tasks.keys() - receipts.keys() <= descendants:
                nodes[target]['canRepairProof'] = True
                nodes[target]['reason'] = 'Review proof changed on unchanged product and prerequisites. Publish the finalized review-handoff and use repair-review.'
    result["activities"] = [nodes[identifier] for identifier in tasks]
    if 'modelPool' in plan:
        result['modelPool'] = model_pool.projection(delivery)
        for item in result['activities']:
            receipt = receipts.get(item['id'])
            if include_assignments:
                item['assignment']['modelPoolSha256'] = model_pool.digest(plan['modelPool'])
                item['assignment']['modelSelectionRequiredForChild'] = True
            if receipt and 'modelSelection' in receipt:
                item['modelSelection'] = copy.deepcopy(receipt['modelSelection'])
                item['modelObservation'] = copy.deepcopy(receipt.get('modelObservation', model_pool.unknown_observation()))
                if include_assignments and (receipt["status"] == "running" or item["status"] == "completed"):
                    item['assignment']['spawnRequest'] = copy.deepcopy(receipt['modelSelection']['spawnRequest'])
    result["edges"] = [{"from": dep, "to": a["id"]} for a in plan["activities"] for dep in a["dependsOn"]]
    result["readyIds"] = [a["id"] for a in result["activities"] if a["status"] == "ready"]
    result["retryIds"] = [a["id"] for a in result["activities"]
                          if approved and a["status"] in {"failed", "stale"}
                          and not a['reassessmentRequired']
                          and all(nodes[dep]["status"] == "completed" for dep in a["dependsOn"])]
    # Current Native writers must record their actual outcome before a retry.
    running = [identifier for identifier, r in receipts.items() if r["status"] == "running"]
    result["runningIds"] = running
    # Changed inputs invalidate proof, never the reservation of a live writer.
    result["retryIds"] = [key for key in result["retryIds"]
                          if key not in running or tasks[key]["kind"] != "write"]
    capacity = plan["maxWorkers"] if plan["delegationAllowed"] else 1
    result["blockers"] = [{"activityId": a["id"], "status": a["status"], "reason": a["reason"]}
                          for a in result["activities"] if a["status"] in {"failed", "blocked", "stale"}]
    if 'orchestration' in plan:
        _project_native(repo, document, delivery, result, check_reference)
    claims = _other_claims(active, delivery)
    from .task_queue import assignment_claims
    claims.extend(assignment_claims(repo, document))
    earlier = list(earlier_writers(delivery))
    if earlier:
        result["unresolvedWriters"] = [{k: r[k] for k in ("activityId", "attempt", "session")} for r in earlier]
        claims.extend((delivery["id"], tasks[r["activityId"]]) for r in earlier)
        capacity -= len(earlier)
    path_key = _path_key(repo)
    for key in ("readyIds", "retryIds"):
        for identifier in result[key][:]:
            reason = _collision(tasks[identifier], claims, path_key, dispatch=True)
            if not reason and 'orchestration' in plan:
                reason = _native_conflict(delivery, tasks[identifier],
                                          [tasks[other] for other in running], path_key)
            if reason:
                result[key].remove(identifier)
                item = nodes[identifier]
                item.update(status="blocked", reason=reason, ownershipConflict=reason)
                if "nativeStartAllowed" in item:
                    item.update(nativeStartAllowed=False, nativeBlocker=reason)
                result["blockers"].append(dict(activityId=identifier, status="blocked", reason=reason))
    held = {s['id'] for s in (document or {}).get('stories', []) if s.get('work', {}).get('column') in ('backlog','done')}
    for identifier in result['retryIds'] + result['readyIds']:
        if held.intersection(tasks[identifier]['storyIds']):
            reason = 'This assignment includes a parked or finished Story.'
            nodes[identifier].update(status='blocked', reason=reason, nativeStartAllowed=False)
            result['blockers'].append(dict(activityId=identifier, status='blocked', reason=reason))
            result['retryIds'] = [i for i in result['retryIds'] if i != identifier]
            result['readyIds'] = [i for i in result['readyIds'] if i != identifier]
    chosen = []
    candidates = result["retryIds"] + result["readyIds"]
    # Finish eligible sibling work before spending a new review attempt on
    # proof that the original reviewer can repair afterwards.
    for identifier in sorted(candidates, key=lambda identifier: bool(nodes[identifier].get('proofOnlyStale'))):
        occupied = set(running + chosen) - {identifier}
        if 'orchestration' in plan and _native_conflict(delivery, tasks[identifier],
                                                       [tasks[other] for other in chosen], path_key):
            continue
        if len(occupied) < capacity and not any(_conflict(tasks[identifier], tasks[other]) for other in occupied):
            chosen.append(identifier)
    result["recommendedIds"] = chosen
    result["summary"] = {state: sum(a["status"] == state for a in result["activities"]) for state in STATES}
    return result


def _lifecycle(result, delivery):
    """Honest fallback: lifecycle evidence, never fabricated implementation work."""
    phases = ("planned", "in_progress", "review", "validation", "acceptance", "accepted")
    labels = ("Approve scope", "Implement Stories", "Review delivery", "Validate Stories", "User acceptance", "Accepted delivery")
    phase = delivery.get("blockedFrom", delivery["status"])
    current = phases.index(phase) if phase in phases else -1
    for i, (identifier, title) in enumerate(zip(phases, labels)):
        status = "completed" if i < current else "blocked" if delivery["status"] == "blocked" and i == current else "running" if i == current else "pending"
        if phase == "accepted":
            status = "completed"
        if delivery["status"] == "cancelled" and status == "running":
            status = "blocked"
        result["activities"].append(dict(id="lifecycle-" + identifier, title=title, kind="lifecycle",
            role=None, skills=[], storyIds=[s["id"] for s in delivery["stories"]], paths=[],
            dependsOn=[] if i == 0 else ["lifecycle-" + phases[i-1]], status=status,
            reason="Native delivery lifecycle; no execution activities were configured.",
            evidence=[], session=None, attempt=None, layer=i, assignment=None))
    result["edges"] = [{"from": "lifecycle-" + phases[i-1], "to": "lifecycle-" + phases[i]} for i in range(1, len(phases))]
    result["summary"] = {state: sum(a["status"] == state for a in result["activities"]) for state in STATES}
    return result


def change_activity(repo, delivery, request, *, bind_sources, bind_evidence, at, check_reference=None,
                    document=None, read_reference=None, confirmed_stop=False):
    _fields(request, ("deliveryId", "activityId", "status", "session"),
            ("attempt", "sourcePaths", "evidence", "reason", "reassessment", "coordinatorSession", "actionKey", "dispatchId", "modelSelection", "modelObservation"))
    stopping = (confirmed_stop and request['status']=='failed' and delivery['status']=='blocked'
                and delivery.get('blockedFrom')=='in_progress')
    _require((delivery["status"] == "in_progress" or stopping)
             and delivery.get("approval", {}).get("scopeSha256") == delivery["scopeSha256"],
             "Activity changes require an approved delivery in progress.")
    _require("executionPlan" in delivery, "Delivery has no approved execution plan.")
    _text(request["session"], "Actual session", 128)
    _require(request["status"] in {"running", "completed", "failed"}, "Activity status must be running, completed or failed.")
    task = next((a for a in delivery["executionPlan"]["activities"] if a["id"] == request["activityId"]), None)
    _require(task is not None, "Unknown activity ID.")
    graph = project_graph(repo, document if document is not None else {"deliveries": [delivery]}, None,
                          delivery["id"], check_reference=check_reference, include_assignments=False)
    state = next(a for a in graph["activities"] if a["id"] == task["id"])
    records = delivery.setdefault("activityReceipts", [])
    latest = {r["activityId"]: r for r in records}
    previous = latest.get(task["id"])
    if confirmed_stop and request["status"] == "failed":
        previous = next((r for r in earlier_writers(delivery)
                         if r["activityId"] == task["id"] and r["attempt"] == request.get("attempt")), previous)
    def observe_model():
        ref = bind_evidence([request['modelObservation']])[0]
        def read_model_observation(reference):
            payload = read_evidence(Path(repo), reference['path'])
            _require(hashlib.sha256(payload).hexdigest() == reference['sha256'], 'Model-observation evidence changed.')
            return payload
        return model_pool.read_observation(delivery, previous, ref, read_model_observation)
    if model_pool.observation_update(request):
        _fields(request, ('deliveryId','activityId','status','session','attempt','coordinatorSession','modelObservation'), ('actionKey',))
        _require(previous is not None and previous['status'] == 'running' and 'modelSelection' in previous,
                 'Model observations update only a running selected child attempt.')
        _require(request['session'] == previous['session'] and type(request['attempt']) is int
                 and request['attempt'] == previous['attempt']
                 and previous.get('reworkRevision',0) == delivery.get('activityReworkRevision',0),
                 'Model observation update has a stale session, attempt or generation.')
        activation = delivery.get('orchestrationActivation', {})
        _require(request['coordinatorSession'] == activation.get('coordinatorSession')
                 and activation.get('scopeSha256') == delivery['scopeSha256'],
                 'Only the current activated coordinator may record a running model observation.')
        model_pool.record_observation(previous, observe_model())
        previous['updatedAt'] = at
        return
    if request["status"] == "running":
        _require(not any(s['id'] in task['storyIds'] and s.get('work', {}).get('column') in ('backlog','done')
                         for s in (document or {}).get('stories', [])), 'Cannot start work on parked or finished Stories.')
        _require("ownershipConflict" not in state, state.get("ownershipConflict"))
        validate_execution_plan(delivery["executionPlan"], delivery["stories"], repo)
        _require(not any(k in request for k in ("attempt", "sourcePaths", "evidence", "reason", "modelObservation")), "Starting an activity creates its attempt; do not supply outcome fields.")
        _require(task["kind"] != "write" or not any(
            r["activityId"] == task["id"] and r["status"] == "running" for r in records),
                 "Confirm the running writer has stopped before a retry.")
        _require(previous is None or state["status"] in {"failed", "stale"}, "Activity already has a current attempt.")
        _require(all(next(a for a in graph["activities"] if a["id"] == dep)["status"] == "completed" for dep in task["dependsOn"]),
                 "Activity prerequisites are not currently completed.")
        if is_review_task(task):
            from .behavior import require_review_inputs
            require_review_inputs(repo, delivery, task)
        running = [identifier for identifier, record in latest.items()
                   if record["status"] == "running" and identifier != task["id"]]
        running.extend(r["activityId"] for r in earlier_writers(delivery))
        plan = delivery["executionPlan"]
        _require(len(running) < (plan["maxWorkers"] if plan["delegationAllowed"] else 1), "Activity worker capacity is exhausted.")
        tasks = {a["id"]: a for a in plan["activities"]}
        if 'orchestration' in plan:
            occupied = [tasks[key] for key, receipt in latest.items() if receipt['status'] == 'running']
            conflict = _native_conflict(delivery, task, occupied, _path_key(repo))
            _require(not conflict, conflict)
        _require(not any(_conflict(task, tasks[other]) for other in running), "Activity ownership overlaps running work.")
        retry = _retry_context(delivery, task['id'])
        if (retry['required'] and 'orchestration' not in delivery['executionPlan']) or 'reassessment' in request:
            _require(previous is not None and 'reassessment' in request,
                     'Repeated diagnostic failure requires a current benefit/resource reassessment before retry.')
            _validate_reassessment(request['reassessment'], retry)
            _require(request['reassessment']['decision'] == 'continue_bounded',
                     'Use an actual owner decision or independent work; this assessment does not authorize another retry.')
        attempt = previous["attempt"] + 1 if previous else 1
        selection = model_pool.prepare_selection(delivery, request)
        records.append(dict(activityId=task["id"], session=request["session"], attempt=attempt,
                            status="running", at=at, updatedAt=at, scopeSha256=delivery["scopeSha256"],
                            dependencies=[dict(activityId=dep, attempt=latest[dep]["attempt"],
                                               receiptSha256=_digest(latest[dep])) for dep in task["dependsOn"]]))
        if 'modelPool' in plan:
            records[-1]['coordinatorSession'] = request['coordinatorSession']
        if selection is not None:
            records[-1]['modelSelection'] = selection
        if 'activityReworkRevision' in delivery:
            records[-1]['reworkRevision'] = delivery['activityReworkRevision']
        if 'dispatchId' in request:
            _require(isinstance(request['dispatchId'], str) and re.fullmatch(r'[0-9a-f]{64}', request['dispatchId']), 'Invalid dispatch identity.')
            records[-1]['dispatchId'] = request['dispatchId']
        if 'reassessment' in request:
            records[-1]['reassessment'] = copy.deepcopy(request['reassessment'])
        return
    _require('reassessment' not in request, 'Reassessment belongs to the new attempt, not its outcome.')
    _require('modelSelection' not in request, 'A child model choice is frozen at start; use a new checked attempt.')
    _require(previous is not None and previous["status"] == "running", "Activity has no running attempt.")
    _require(previous.get('reworkRevision', 0) == delivery.get('activityReworkRevision', 0),
             'Activity belongs to an earlier rework round; its result cannot complete current work.')
    _require(type(request.get("attempt")) is int and request["attempt"] == previous["attempt"]
             and request["session"] == previous["session"], "Activity session or attempt is stale.")
    if 'modelSelection' in previous:
        if 'modelObservation' in request:
            observed = observe_model()
        else:
            observed = previous.get('modelObservation', model_pool.unknown_observation())
        if request['status'] == 'completed':
            _require(not model_pool.attempt_mismatch(previous, [observed]),
                     'Known child model mismatch or rejected launch cannot be successful completion; retain it on a failed attempt.')
        model_pool.record_observation(previous, observed)
    else:
        _require('modelObservation' not in request, 'Only a selected child can report model-pool observations.')
    if request["status"] == "completed":
        _require("reason" not in request, "Completed activity does not take a failure reason.")
        _require(state["status"] == "running",
                 f"Activity inputs changed since start for {task['id']} attempt {previous['attempt']}. "
                 "Read continuation-context for this delivery. Confirm the host attempt has ended before recording its failed outcome. "
                 "Changed product requires fresh prerequisite and review attempts under the existing allowance. "
                 "Use relocate-bindings only for identical historical read inputs.")
        if task["kind"]=="write" and delivery.get("workflow",{}).get("coreReviewRequired"):
            from .core_review import stage
            _require(stage(delivery,previous)=="expansion", "Writer completion requires independent usable-core review and checked expansion in this same attempt.")
        _source_scope(task, request.get("sourcePaths"))
        bindings = bind_sources(request["sourcePaths"])
        evidence = bind_evidence(request.get("evidence"))
        if task['kind'] == 'write':
            from .behavior import require_writer
            require_writer(repo, delivery, task['id'], bindings, evidence, completion=True)
        if is_review_task(task):
            _require(len(evidence) == 1, "Review completion binds only its immutable review-handoff.")
            def read(ref):
                if read_reference:
                    return read_reference(ref)
                payload = read_evidence(Path(repo), ref['path'])
                _require(hashlib.sha256(payload).hexdigest() == ref['sha256'], 'Review handoff changed.')
                return payload
            report=read_handoff(repo, delivery, previous, evidence[0], bindings, read, completing=True)
            previous["reviewAssessment"]={k:copy.deepcopy(report[k]) for k in ("findings","outcomeAssessment") if k in report}
        if 'hostRun' in previous:
            from .host_execution import confirm_return
            confirm_return(delivery, previous, bindings)
        previous["sourceBindings"] = bindings
        previous["evidence"] = evidence
    else:
        _require("sourcePaths" not in request and "evidence" not in request, "Failed activity takes a reason, not completion bindings.")
        _text(request.get("reason"), "Activity failure reason", 2000)
        if 'hostRun' in previous:
            from .host_execution import confirm_return
            confirm_return(delivery, previous, [], failed=True, rejected=confirmed_stop=='rejected')
        previous["reason"] = request["reason"]
    previous.update(status=request["status"], updatedAt=at)
    if request["status"] == "completed" and task["kind"] == "write":
        from .behavior import require_review_inputs
        for review in delivery['executionPlan']['activities']:
            if is_review_task(review) and task['id'] in review['dependsOn']:
                require_review_inputs(repo, delivery, review, finishing=task['id'])
