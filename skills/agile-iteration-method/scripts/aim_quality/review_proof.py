# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/review_proof.py
"""Typed review handoffs and append-only correction of their evidence bindings.

No product work is started, no allowance is changed, and no owner is accepted.
Host identity/finality remain declarations; current bytes and receipt fences
are checked by the containing CAS transaction.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re

from .review import check_review


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def fields(value, required, optional=()):
    require(isinstance(value, dict) and set(required) <= set(value) <= set(required) | set(optional),
            "Review proof has missing or unsupported fields.")


def start_digest(receipt):
    keys = ("activityId", "session", "attempt", "at", "scopeSha256", "dependencies",
            "reworkRevision", "coordinatorSession", "dispatchId", "modelSelection", "writeBaseline")
    return digest({k: receipt[k] for k in keys if k in receipt})


def is_review_task(task):
    """Final review or an explicit Reviewer assessment; never generic diagnosis."""
    return isinstance(task, dict) and (task.get("kind") == "review" or
        task.get("kind") == "read" and task.get("role") == "reviewer")


def target(delivery, activity_id, attempt):
    require(type(attempt) is int and attempt >= 1, "Invalid review attempt.")
    task = next((a for a in delivery.get("executionPlan", {}).get("activities", [])
                 if a["id"] == activity_id), None)
    receipt = next((r for r in delivery.get("activityReceipts", [])
                    if r["activityId"] == activity_id and r["attempt"] == attempt), None)
    require(is_review_task(task), "Only final-review or typed reviewer read proof may be corrected.")
    require(receipt is not None, "Review receipt does not exist.")
    return task, receipt


def latest(delivery, receipt):
    require(receipt == next(r for r in reversed(delivery["activityReceipts"])
                            if r["activityId"] == receipt["activityId"]),
            "Review proof refers to a superseded attempt.")
    require(receipt.get("reworkRevision", 0) == delivery.get("activityReworkRevision", 0),
            "Review proof refers to an earlier work generation.")


def handoff_metadata(delivery, receipt):
    return dict(version=1, finalized=True, activityId=receipt["activityId"],
                attempt=receipt["attempt"], startSha256=start_digest(receipt),
                reworkRevision=receipt.get("reworkRevision", 0))


def requirements(delivery, repo=None, *, stage="delivery"):
    require(stage in ("delivery", "core", "read"), "Unknown review stage.")
    result = copy.deepcopy({"goal":delivery['goal'], "intents":delivery['intents'],
        "epics":delivery['epics'], "stories":delivery['stories'],
        "planEvidence":delivery['planEvidence'],
        "sharedRequirements":delivery.get('qualityPlan',{}).get('sharedRequirements',[])})
    plan = delivery.get("qualityPlan", {})
    if plan.get("projectChecks", {}).get("rules"):
        result["projectChecks"] = copy.deepcopy(plan["projectChecks"]["rules"])
        if stage == "delivery" and "projectExclusions" in plan:
            result["projectExclusions"] = copy.deepcopy(plan["projectExclusions"])
    entry = plan.get("reviewPolicy", {}).get("coldStart")
    # This observation concerns the integrated user journey. Individual
    # writers and preparatory reads may only have a subset of its inputs.
    if entry and stage == "delivery":
        result["coldStart"] = entry
    if 'requestContext' in delivery:
        require(repo is not None, 'Original source requirements need the repository context.')
        from .source_request import read_context
        result['requestContext'] = copy.deepcopy(delivery['requestContext'])
        result['sourceRequest'] = read_context(repo, delivery)
    return result


def read_handoff(repo, delivery, receipt, reference, bindings, read_reference, *,
                 completing=False, eligible=False):
    task, _ = target(delivery, receipt['activityId'], receipt['attempt'])
    early = task['kind'] == 'read'
    if early and receipt['status'] == 'completed':
        require(bindings == receipt['sourceBindings'],
                'Historical review handoff must retain the exact original source bindings.')
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "Review handoff contains duplicate JSON keys.")
            result[key] = value
        return result
    payload = read_reference(reference)
    report = json.loads(payload, object_pairs_hook=pairs)
    require(reference['path'] == '.aim/review-' + reference['sha256'] + '.json',
            'Final review must use the immutable review-handoff publication path.')
    require(isinstance(report, dict) and report.get("handoff") == handoff_metadata(delivery, receipt),
            "Final review needs a finalized immutable review-handoff for this exact activity start.")
    require(report['handoff']['finalized'] is True and type(report['handoff']['version']) is int,
            'Review handoff finalization must be explicit.')
    require(report.get("scopeSha256") == delivery["scopeSha256"] and report.get("sources") == bindings,
            "Review handoff does not bind the unchanged product scope and sources.")
    require(report.get('originalRequirements') == requirements(delivery, repo, stage="read" if early else "delivery"),
            'Review handoff must retain original product requirements.')
    if completing or early:
        require(isinstance(report.get('reviewer'), dict)
                and report['reviewer'].get('session') == receipt["session"],
                "Only the actual reviewer may finalize this handoff.")
    policy = delivery.get("qualityPlan", {}).get("reviewPolicy", {"mode": "independent"})
    historical_sources = {}
    if early:
        from .binding_relocation import effective_bindings
        preserved = effective_bindings(delivery, receipt) if receipt['status'] == 'completed' else bindings
        # Only the exact original source pair resolves to its already recorded
        # identical input. The handoff payload above and other proof references
        # always use their own immutable references, never this source mapping.
        historical_sources = {original['path']: (original, effective)
                              for original, effective in zip(bindings, preserved)}
    def reviewed_source(root, reference):
        pair = historical_sources.get(reference['path'])
        effective = pair[1] if pair is not None and pair[0] == reference else reference
        return read_reference(effective), True
    assessment = check_review(repo, report, [r["path"] for r in bindings],
        require_independent=early or policy["mode"] == "independent",
        allowed_exceptions=("trivial",) if not early and policy["mode"] == "self" else (),
        read_reference=reviewed_source)
    allowed = set() if eligible else {"Unresolved material finding: " + i
                                      for i in assessment["unresolvedMaterialFindings"]}
    if not eligible and report.get("outcomeAssessment", {}).get("status") in {"gap", "unproven"}:
        allowed.add("Original product outcome remains " + report["outcomeAssessment"]["status"])
    require(not [d for d in assessment["diagnostics"] if d not in allowed],
            "Review handoff requirements not met: " + "; ".join(assessment["diagnostics"]))
    known = receipt.get('reviewAssessment')
    if known is not None:
        fields(known, ('findings', 'outcomeAssessment'))
        require(isinstance(known['findings'], list), 'Stored review findings must be retained.')
        retained = {f['id'] for f in report['findings']
                    if f['severity'] == 'material' and f['status'] == 'open'}
        require(all(f['id'] in retained for f in known['findings']
                    if f.get('severity') == 'material' and f.get('status') == 'open'),
                'Administrative proof correction cannot clear a known open material finding.')
        previous = known['outcomeAssessment']
        if isinstance(previous, dict) and previous.get('status') in {'gap', 'unproven'}:
            require(report.get('outcomeAssessment', {}).get('status') in {'gap', 'unproven'},
                    'Administrative proof correction cannot clear a known product outcome gap.')
    tasks = {a['id']: a for a in delivery['executionPlan']['activities']}
    authors = {r['session'] for r in delivery.get('activityReceipts', [])
               if tasks[r['activityId']]['kind'] == 'write'
               and r.get('reworkRevision', 0) == receipt.get('reworkRevision', 0)}
    declared = {a['session'] for a in report['implementers']}
    require(authors <= declared, 'Review handoff must disclose every recorded implementation session.')
    return report


def effective_evidence(delivery, receipt):
    evidence = receipt.get("evidence", [])
    for record in delivery.get("reviewProofCorrections", []):
        if (record["activityId"], record["attempt"], record["receiptSha256"]) == (
                receipt["activityId"], receipt["attempt"], digest(receipt)):
            evidence = [record["handoff"]]
    return copy.deepcopy(evidence)


REQUEST = ("deliveryId", "activityId", "attempt", "receiptSha256", "handoff",
           "coordinatorSession", "reason")
OPTIONAL = ("operatorSession", "authority")
RECORD = ("version", "scopeSha256", "activityId", "attempt", "receiptSha256",
          "handoff", "coordinatorSession", "operatorSession", "reason", "authority",
          "requestSha256", "reworkRevision", "oldEvidence", "observedEvidence",
          "previousEvidence", "priorReadiness", "at")


def repair_scope(delivery, request):
    return digest(dict(operation="repair-review", scopeSha256=delivery["scopeSha256"],
                       **{k: request[k] for k in REQUEST if k != "reason"},
                       operatorSession=request.get("operatorSession", request["coordinatorSession"])))


def validate_records(delivery):
    seen = set()
    effective = {}
    for record in delivery.get("reviewProofCorrections", []):
        fields(record, RECORD)
        _, receipt = target(delivery, record["activityId"], record["attempt"])
        require(type(record["version"]) is int and record["version"] == 1,
                "Invalid review-proof correction version.")
        require(receipt["status"] == "completed" and record["receiptSha256"] == digest(receipt),
                "Original corrected review receipt changed.")
        require(record["scopeSha256"] == delivery["scopeSha256"]
                and record["reworkRevision"] == receipt.get("reworkRevision", 0)
                and record["oldEvidence"] == receipt["evidence"],
                "Review-proof correction has a different scope, generation or original proof.")
        require(record["requestSha256"] not in seen, "Duplicate review-proof correction.")
        seen.add(record["requestSha256"])
        request = {k: record[k] for k in REQUEST if k != "deliveryId"}
        request["deliveryId"] = delivery["id"]
        if record["operatorSession"] != record["coordinatorSession"]:
            request.update(operatorSession=record["operatorSession"], authority=record["authority"])
        require(record["requestSha256"] == digest(request), "Review-proof correction request changed.")
        require(isinstance(record["observedEvidence"], list)
                and len(record["observedEvidence"]) == len(record["previousEvidence"]),
                "Review-proof correction must retain the observed proof anomaly.")
        key = (record['activityId'], record['attempt'])
        require(record['previousEvidence'] == effective.get(key, receipt['evidence']),
                'Review-proof correction chain changed.')
        for observed, previous in zip(record['observedEvidence'], record['previousEvidence']):
            fields(observed, ('path','expectedSha256','observedSha256'))
            require(observed['path'] == previous['path'] and observed['expectedSha256'] == previous['sha256']
                    and (observed['observedSha256'] is None or isinstance(observed['observedSha256'], str)
                         and re.fullmatch('[0-9a-f]{64}', observed['observedSha256'])),
                    'Review-proof correction anomaly changed.')
        effective[key] = [record['handoff']]
        require((record['operatorSession'] != record['coordinatorSession']) == (record['authority'] is not None),
                'External review-repair operator requires scoped human authority.')
        activations = delivery.get('orchestrationActivationHistory', []) + [delivery.get('orchestrationActivation', {})]
        require(any(a.get('coordinatorSession') == record['coordinatorSession'] for a in activations),
                'Review-proof correction coordinator was never activated.')
        if record["authority"] is not None:
            require(record["authority"].get("kind") == "user"
                    and record["authority"].get("scopeSha256") == repair_scope(delivery, request),
                    "Invalid scoped human review-repair authority.")


def repair(repo, document, request, *, bind, observe, read_reference, check_graph,
           bind_authority, at):
    fields(request, REQUEST, OPTIONAL)
    delivery = next((d for d in document["deliveries"] if d["id"] == request["deliveryId"]), None)
    require(delivery is not None and delivery["status"] not in {"accepted", "cancelled", "completed"},
            "Historical accepted or cancelled deliveries cannot be repaired.")
    require(delivery.get("blockedFrom", delivery["status"]) in {"in_progress", "review", "validation", "acceptance"},
            "Review-proof recovery requires an approved active delivery.")
    task, receipt = target(delivery, request["activityId"], request["attempt"])
    require(receipt["status"] == "completed" and digest(receipt) == request["receiptSha256"],
            "Review-proof recovery must name the exact original terminal receipt.")
    latest(delivery, receipt)
    require(not any(r["status"] == "running" for r in delivery["activityReceipts"]),
            "Finish actual running work before review-proof recovery.")
    coordinator = delivery.get("orchestrationActivation", {}).get("coordinatorSession")
    require(request["coordinatorSession"] == coordinator,
            "Review-proof recovery requires the currently activated coordinator.")
    operator = request.get("operatorSession", coordinator)
    require(isinstance(operator, str) and bool(operator.strip()), "Invalid repair operator session.")
    authority = None
    if operator != coordinator:
        require("authority" in request and request["authority"].get("kind") == "user",
                "An external repair operator needs actual scoped human repair authority.")
        authority = bind_authority(request["authority"], repair_scope(delivery, request))
    else:
        require(not any(k in request for k in OPTIONAL),
                "The actual coordinator needs no additional repair authority.")
    require(isinstance(request["reason"], str) and bool(request["reason"].strip())
            and len(request["reason"]) <= 2000, "A bounded truthful repair reason is required.")
    for old in delivery.get("reviewProofCorrections", []):
        if old["requestSha256"] == digest(request):
            bind(old["handoff"])
            check_graph(document, delivery)
            return old, False
    bindings = receipt["sourceBindings"]
    product = delivery.get("productBindings", bindings)
    preserved = bindings
    if task['kind'] == 'read':
        from .binding_relocation import effective_bindings
        preserved = effective_bindings(delivery, receipt)
    require((all(original != effective or original in product
                 for original, effective in zip(bindings, preserved))
             if task['kind'] == 'read' else product == bindings),
            "Review-proof recovery cannot replace reviewed product bindings.")
    for ref in preserved:
        bind(ref, product=True)
    handoff = bind(request["handoff"])
    report = read_handoff(repo, delivery, receipt, handoff, bindings, read_reference)
    require(report.get("originalRequirements") is not None,
            "Recovered review must retain original product requirements.")
    previous = effective_evidence(delivery, receipt)
    observed = [observe(ref) for ref in previous]
    retired = previous + receipt['evidence']
    for key in ('reviewEvidence','validationEvidence'):
        for ref in delivery.get(key,[]):
            if ref not in retired:
                bind(ref)
    for criterion in delivery.get('criterionEvidence',[]):
        for ref in criterion['evidence']:
            if ref not in retired:
                bind(ref)
    record = dict(version=1, scopeSha256=delivery["scopeSha256"], activityId=receipt["activityId"],
        attempt=receipt["attempt"], receiptSha256=digest(receipt), handoff=handoff,
        coordinatorSession=coordinator, operatorSession=operator, reason=request["reason"],
        authority=authority, requestSha256=digest(request), reworkRevision=receipt.get("reworkRevision", 0),
        oldEvidence=copy.deepcopy(receipt["evidence"]), observedEvidence=observed,
        previousEvidence=previous, priorReadiness={}, at=at)
    delivery.setdefault("reviewProofCorrections", []).append(record)
    check_graph(document, delivery)
    for key in ("reviewEvidence", "validationEvidence", "criterionEvidence", "acceptanceSha256", "correctionContextSha256"):
        if key in delivery:
            record["priorReadiness"][key] = delivery.pop(key)
    phase = delivery.get('blockedFrom', delivery['status'])
    resumed = "in_progress" if phase == 'in_progress' else 'review'
    if delivery["status"] == "blocked":
        record["priorReadiness"]["block"] = {"from": delivery['blockedFrom'], "reason": delivery['reason']}
        delivery['blockedFrom'] = resumed
    else:
        delivery['status'] = resumed
    for snapshot in delivery["stories"]:
        next(s for s in document["stories"] if s["id"] == snapshot["id"])["status"] = resumed
    return record, True
