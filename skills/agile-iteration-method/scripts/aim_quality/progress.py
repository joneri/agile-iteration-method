# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/progress.py
"""Read-only product proof, committed bookkeeping and reported resource feedback.

The caller supplies the canonical document. This projection does not re-read
proof bytes or authenticate host declarations, infer acceptance, or grant work.
Missing observations, rejected commands and host costs stay unknown. Native
campaigns may repeat a shared host event, so their totals are never added here.
"""
from __future__ import annotations

import copy
from collections import Counter
from datetime import datetime, timedelta, timezone

from .deferral import execution_active, digest
from .story_work import earlier_writers


# These receipts describe authority, phase or evidence bookkeeping. Activity
# starts/completions and core observations can include actual product work;
# their action names alone do not establish that the work was administrative.
ADMINISTRATIVE_ACTIONS = frozenset({
    'approve', 'review', 'validate', 'acceptance', 'accept', 'execution-focus',
    'repair-review', 'unblock', 'block', 'reconcile', 'relocate-bindings',
})


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return result.astimezone(timezone.utc) if result.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def _core_progress(deliveries):
    passed, assessments = [], []
    for delivery in deliveries:
        checkpoints = {digest(c): c for c in delivery.get('coreCheckpoints', [])}
        reviews = delivery.get('coreReviews', [])
        expansions = {(e['checkpointSha256'], e['reviewSha256'])
                      for e in delivery.get('coreExpansions', [])}
        if reviews:
            last = reviews[-1]
            assessments.append(dict(deliveryId=delivery['id'], checkpointSha256=last['checkpointSha256'],
                                    eligible=last['eligible'], at=last['at']))
        for event in reviews:
            checkpoint = checkpoints.get(event['checkpointSha256'])
            if (event['eligible'] is not True or checkpoint is None
                    or not checkpoint.get('sourceBindings') or not checkpoint.get('evidence')):
                continue
            expanded = (event['checkpointSha256'], digest(event)) in expansions
            passed.append(dict(kind='passed_independent_core', deliveryId=delivery['id'],
                checkpointSha256=event['checkpointSha256'], activityId=checkpoint['activityId'],
                attempt=checkpoint['attempt'], report=copy.deepcopy(event['report']),
                reviewerSession=event['reviewerSession'], at=event['at'], expanded=expanded,
                evidenceStatus='committed_historical_proof_not_rechecked'))
    dated = [p for p in passed if timestamp(p['at']) is not None]
    latest = max(dated, key=lambda p: timestamp(p['at']), default=None)
    return latest, assessments, len(passed) != len(dated)


def _native_progress(campaign):
    """Select an actual recorded improvement under Native's comparison rule.

    Native assessment validates the stream separately. The same chronological
    comparison contract is applied once here to locate its supporting record;
    a component pass or a stale/different baseline never becomes product proof.
    """
    actual = {digest(r['observation']): r for r in campaign['observations']
              if r.get('evidence') and r.get('sourceBindings')}
    latest, best, proven = None, {}, None
    for observation in sorted(campaign['campaign']['observations'], key=lambda o: o['attempt']):
        kind = observation['kind']
        if kind == 'baseline' and observation['usable']:
            latest = observation
            key = tuple(observation[k] for k in ('comparisonKey', 'metric', 'direction'))
            best.setdefault(key, observation['value'])
        elif kind == 'integrated_progress' and latest is not None:
            key = tuple(observation[k] for k in ('comparisonKey', 'metric', 'direction'))
            valid = (observation['baselineId'] == latest['baselineId']
                     and key == tuple(latest[k] for k in ('comparisonKey', 'metric', 'direction')))
            previous = best.get(key)
            better = (observation['value'] > max(previous, latest['value']) if observation['direction'] == 'higher'
                      else observation['value'] < min(previous, latest['value'])) if previous is not None else False
            if not valid or not better:
                continue
            best[key] = observation['value']
            baseline = actual.get(digest(latest), {})
            record = actual.get(digest(observation))
            if record is not None and baseline.get('sourceCheckpoint', {}).get('kind') in {'inline', 'git'}:
                proven = dict(kind='comparable_native_integrated_progress', outcomeId=campaign['outcomeId'],
                    deliveryId=record['deliveryId'], attempt=observation['attempt'],
                    observationSha256=digest(observation),
                    measurement={k: observation[k] for k in ('baselineId', 'comparisonKey', 'metric', 'direction', 'value')},
                    evidence=copy.deepcopy(record['evidence']), at=None,
                    evidenceStatus='committed_historical_proof_not_rechecked')
    return proven


def _administration(document, latest_core, native_progress, undated_core):
    receipts = document.get('continuationReceipts', [])
    boundary = timestamp(latest_core['at']) if latest_core else None
    # Native observations lack wall time/revision, so global ordering against
    # core and continuation events cannot be reconstructed from their attempt.
    boundary_unknown = bool(native_progress) or undated_core
    after, uncertain = [], []
    for record in receipts:
        if boundary is None:
            (uncertain if boundary_unknown else after).append(record)
        else:
            at = timestamp(record.get('at'))
            if at is None or at == boundary:
                uncertain.append(record)
            elif at > boundary:
                after.append(record)
    known_admin = [r for r in after if r['action'] in ADMINISTRATIVE_ACTIONS]
    unknown_admin = [r for r in uncertain if r['action'] in ADMINISTRATIVE_ACTIONS]
    counts = Counter(r['action'] for r in known_admin)
    repeated = sorted(action for action, count in counts.items() if count > 1)
    exact = not boundary_unknown and not uncertain
    return dict(boundary='latest_passed_core' if latest_core else 'no_dated_product_checkpoint',
        committedSinceCheckpoint=len(after) if exact else None,
        knownAfterCheckpoint=len(after) if boundary is not None or not boundary_unknown else None,
        knownAdministrativeTransitions=len(known_admin),
        administrativeStreak=len(known_admin) if exact else None,
        sameTimeOrderingUnknown=len(unknown_admin),
        checkpointOrderingUnknown=boundary_unknown,
        repetitionObserved=bool(repeated), repeatedActions=repeated,
        coverage='committed_continuation_receipts_only', rejectedOrUnobservedCommands='unknown',
        unobservedHostWork='unknown')


def project(document, *, next_action=None):
    """Project committed evidence only; optionally retain the checked next action.

    Feedback cannot dispatch work or change Native resource policy. Per-campaign
    figures are reported observations, never a deduplicated host-wide bill.
    """
    if not isinstance(document, dict) or not isinstance(document.get('deliveries'), list):
        raise ValueError('Progress projection requires a canonical delivery document.')
    from .orchestration_runtime import assessment, campaigns, native_graph
    latest_core, core_assessments, undated_core = _core_progress(document['deliveries'])
    active_outcomes = set()
    for delivery in document['deliveries']:
        if execution_active(document, delivery):
            graph = native_graph(delivery)
            active_outcomes.update(o['id'] for o in
                (graph['outcomes'] if graph is not None else delivery.get('intents', [])))
    native_progress, per_campaign, consequences = [], [], []
    for campaign in campaigns(document):
        result = assessment(campaign, document=document, owner_priority=document.get('orchestration', {}).get('ownerPriority', []))
        proven = _native_progress(campaign)
        if proven is not None:
            native_progress.append(proven)
        per_campaign.append(dict(outcomeId=campaign['outcomeId'], **copy.deepcopy(result['resources'])))
        consequences.append(dict(outcomeId=campaign['outcomeId'], executionActive=campaign['outcomeId'] in active_outcomes,
            budgetExhausted=result['budgetExhausted'],
            attemptsUsed=result['attemptsUsed'], attemptBudget=result['attemptBudget'],
            recommendation=copy.deepcopy(result['recommendation'])))
    administration = _administration(document, latest_core, native_progress, undated_core)
    constrained = next((c for c in consequences if c['executionActive'] and (c['budgetExhausted'] or
        c['recommendation']['action'] in {'request_owner_choice', 'work_owner_priority_first', 'work_independent_ready'})), None)
    selected = (copy.deepcopy(next_action) if next_action is not None else
                copy.deepcopy(constrained['recommendation']) if constrained else
                dict(operation='continue_supported_work'))
    action = selected.get('operation', selected.get('action')) if isinstance(selected, dict) else selected
    if administration['repetitionObserved']:
        why = 'Committed bookkeeping repeats without a newer dated product checkpoint. Use the supported repair or the currently authorized product action.'
    elif next_action is not None:
        why = (selected.get('reason') or selected.get('why')) if isinstance(selected, dict) else None
        why = why or 'Follow the checked next action; Native consequences retain existing limits on other work.'
    elif constrained:
        why = constrained['recommendation']['why']
    else:
        why = 'Follow the checked next action; source edits and phase changes alone do not establish product progress.'
    return dict(version=1,
        productProgress=dict(latestCoreCheckpoint=copy.deepcopy(latest_core),
            latestCoreAssessments=core_assessments, nativeIntegratedProgress=native_progress,
            chronology='partial' if native_progress or undated_core else 'core_event_times',
            sourceEditsAndPhaseChangesProveProgress=False, acceptanceInferred=False),
        administration=administration,
        resources=dict(perCampaign=per_campaign,
            knownTotals=copy.deepcopy(per_campaign[0]['knownTotals']) if len(per_campaign) == 1 else None,
            aggregation='single_campaign_reported_only' if len(per_campaign) == 1 else
                        'per_campaign_overlap_unknown' if per_campaign else 'unavailable',
            unobservedHostUse='unknown', unobservedUnits='unknown'),
        recommendation=dict(action=action, nextAction=selected, why=why,
            nativeConsequences=consequences, authorityGranted=False))


# A confirmation is a recent observation, never a lease on the worker's files.
CONFIRMATION_WINDOW = timedelta(minutes=5)


def liveness(receipt, now=None, *, delivery=None):
    """A start or model observation cannot attest to current execution."""
    now = now or datetime.now(timezone.utc)
    start = timestamp(receipt["at"])
    stamp = timestamp(receipt.get("heartbeat", {}).get("observedAt"))
    result = dict(status="unknown", lastConfirmedAt=None)
    if delivery and receipt.get("reworkRevision", 0) != len(delivery.get("reworkHistory", [])):
        return dict(result, status="stale")
    if not start or start > now:
        return result
    if stamp and start <= stamp <= now:
        result["lastConfirmedAt"] = stamp.isoformat()
    # A checkpoint hands work to the reviewer while the writer keeps its reservation.
    # The pre-handoff confirmation cannot attest to later corrections or expansion.
    if delivery and delivery.get("coreCheckpoints"):
        from .core_review import checkpoints, reviews
        checkpoints_for_attempt = checkpoints(delivery, receipt)
        if checkpoints_for_attempt:
            verdicts = reviews(delivery, checkpoints_for_attempt[-1])
            if not verdicts:
                return dict(result, status="waiting_review")
            verdict = verdicts[-1]
            boundary = timestamp(verdict["at"])
            if not boundary or not stamp or stamp <= boundary:
                if not verdict["eligible"]:
                    return dict(result, status="pending_rework")
                if boundary and now - boundary >= CONFIRMATION_WINDOW:
                    return dict(result, status="stale")
                return result
    if result["lastConfirmedAt"] and now - stamp < CONFIRMATION_WINDOW:
        return dict(result, status="working", expiresAt=(stamp + CONFIRMATION_WINDOW).isoformat())
    if now - start >= CONFIRMATION_WINDOW:
        result["status"] = "stale"
    return result


def activity_target(delivery, receipt):
    return dict(deliveryId=delivery["id"], scopeSha256=delivery["scopeSha256"],
                coordinatorSession=delivery.get("orchestrationActivation", {}).get("coordinatorSession"),
                activityId=receipt["activityId"], session=receipt["session"], attempt=receipt["attempt"])


ACTIVITY_GUIDANCE = {
    "working": ("Recent confirmation", "Monitor progress."),
    "unknown": ("No current confirmation", "Check the host session. Keep its reservation until stopped."),
    "stale": ("Confirmation overdue", "Check the host before recovery. Reservation retained."),
    "queued": ("No current attempt", "Check dependencies and available capacity."),
    "pending_rework": ("Changes requested", "Start the next correction when ready."),
    "interrupted": ("Session stopped", "Check partial changes before retrying."),
    "failed": ("Attempt failed", "Inspect the failure before retrying."),
    "blocked": ("Delivery blocked", "Resolve the blocker before resuming."),
    "waiting_review": ("Ready for review", "Check the review assignment."),
    "waiting_validation": ("Review recorded", "Validate the integrated result."),
    "waiting_owner": ("Decision pending", "Review the proposed delivery."),
}


def _state(status, reason=None):
    default, action = ACTIVITY_GUIDANCE[status]
    return dict(status=status, reason=reason or default, nextAction=action)


def story_state(delivery, rows):
    phase = delivery["status"]
    if phase == "blocked":
        return _state("blocked", delivery["reason"])
    if any(r.get("proofStale") for r in rows) and not any(r["status"] == "working" for r in rows):
        return dict(_state("stale", "Source or proof changed"),
                    nextAction="Check the graph and refresh the affected evidence.")
    if phase in ("acceptance", "validation", "review"):
        return _state({"review": "waiting_review", "validation": "waiting_validation",
                      "acceptance": "waiting_owner"}[phase])
    if phase == "planned":
        return _state("waiting_owner", "Plan approval requested")
    for status in ("working", "failed", "interrupted"):
        match = next((r for r in rows if r["status"] == status), None)
        if match:
            return _state(status, match.get("reason"))
    for status in ("waiting_review", "pending_rework", "stale", "unknown"):
        match = next((r for r in rows if r["status"] == status), None)
        if match:
            return _state(status, match.get("reason"))
    if rows and all(r["status"] == "completed" for r in rows):
        return _state("waiting_review")
    if delivery.get("reworkHistory") and not any(r["status"] == "completed" for r in rows):
        return _state("pending_rework", delivery["reworkHistory"][-1]["reason"])
    return _state("queued")


def _counts(rows):
    return dict(activities=len(rows), stories=len({s for r in rows for s in r["storyIds"]}),
                deliveries=len({r["deliveryId"] for r in rows}))


def _reservation(delivery, task, receipt, signal):
    target = activity_target(delivery, receipt)
    preview = dict(target, storyIds=task["storyIds"], startedAt=receipt["at"], paths=task["paths"], **signal)
    preview.update(_state(signal["status"]))
    preview["stopPreview"] = dict(
        target=target, event="stopped",
        requires="Terminal host state, reason and confirmation that no writer survives.",
        effect="Record this attempt as failed and release its reservation. Keep the delivery phase.")
    if signal["status"] == "working":
        source = receipt["heartbeat"]
        preview["agentId"] = source.get("agentId") if source["source"] == "host" else None
    return preview


def activity_report(document, store_hash, delivery_id=None, *, now=None, graphs=(), repo=None):
    """Aggregate once per attempt, then once per distinct Story and delivery."""

    now = now or datetime.now(timezone.utc)
    stories, diagnostics = {}, []
    projected = {g["deliveryId"]: g for g in graphs}
    work = {s['id']:s['work']['column'] for s in document['stories'] if 'work' in s}
    for delivery in document["deliveries"]:
        key = delivery["id"]
        if delivery_id and key != delivery_id:
            continue
        if delivery["status"] in ("accepted", "cancelled", "completed"):
            continue
        if delivery["status"] == "planned" and not delivery.get("planApprovalRequested"):
            continue
        latest = {r["activityId"]: r for r in delivery.get("activityReceipts", [])}
        graph = projected.get(key)
        if graph is None and repo and any(r["status"] == "completed" for r in latest.values()):
            from .graph import project_graph
            graph = project_graph(repo, document, store_hash, key, include_assignments=False)
        stale = {a["id"] for a in (graph or {}).get("activities", []) if a["status"] == "stale"}
        revision = len(delivery.get("reworkHistory", []))
        by_story = {s["id"]: [] for s in delivery["stories"]}
        tasks = {task["id"]: task for task in delivery.get("executionPlan", {}).get("activities", [])}
        for old in earlier_writers(delivery):
            task = tasks[old["activityId"]]
            signal = dict(status="stale", lastConfirmedAt=None)
            diagnostics.append(_reservation(delivery, task, old, signal))
            for sid in task["storyIds"]:
                by_story[sid].append(dict(signal, activityId=task["id"], attempt=old["attempt"],
                                          reason="Earlier writer has no recorded stop"))
        for task in tasks.values():
            r = latest.get(task["id"])
            row = dict(status="pending", activityId=task["id"])
            if r and (r["status"] == "running" or r.get("reworkRevision", 0) == revision):
                row.update(status=r["status"], attempt=r["attempt"])
                if r["status"] == "running":
                    signal = liveness(r, now, delivery=delivery)
                    row.update(signal)
                    diagnostics.append(_reservation(delivery, task, r, signal))
                elif r["status"] == "failed":
                    row["reason"] = r["reason"]
                    if r.get("hostStop") in ("terminated", "cancelled"):
                        row["status"] = "interrupted"
                elif task["id"] in stale:
                    row.update(status="stale", proofStale=True, reason="Source or proof changed")
                confirmed = timestamp(r.get("heartbeat", {}).get("observedAt"))
                if confirmed and confirmed <= now and r["status"] != "running":
                    row["lastConfirmedAt"] = confirmed.isoformat()
            if task["kind"] == "review" and row["status"] == "pending":
                continue
            for sid in task["storyIds"]:
                by_story[sid].append(row)
        for sid, rows in by_story.items():
            if work.get(sid) in ('done', 'backlog', 'review'):
                continue
            status = story_state(delivery, rows)
            stamps = [r["lastConfirmedAt"] for r in rows if r.get("lastConfirmedAt")]
            stories[sid] = dict(status, lastConfirmedAt=max(stamps, default=None), attempts=rows)
    active = [r for r in diagnostics if r["status"] == "working"]
    agents = {r["agentId"] for r in active}
    return dict(storeSha256=store_hash, stories=stories, diagnostics=diagnostics,
                statusCounts=dict(Counter(s["status"] for s in stories.values())),
                registered=_counts(diagnostics),
                active=dict(_counts(active), agents=len(agents) if agents and None not in agents else None))


def observation_activity(story, entry):
    """An imported snapshot cannot attest to a currently running session."""
    if story["column"] not in ("in_progress", "review"):
        return None
    if story.get("sourceStale"):
        return dict(_state("stale", "Observation source changed"), nextAction="Refresh the observation.")
    if story.get("waitingForOwner"):
        return _state("waiting_owner")
    if story.get("ownerDecisionState") == "changes_requested" or entry["reportedState"] == "rework_required":
        return _state("pending_rework")
    related = [a for a in entry["graph"]["activities"] if story["id"] in a["storyIds"]]
    for status in ("blocked", "failed"):
        row = next((a for a in related if a["status"] == status), None)
        if row:
            return _state(status, row["reason"])
    if story["column"] == "review":
        return _state("waiting_review")
    return dict(_state("unknown", "Imported observation"), nextAction="Check the original session.")
