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
from datetime import datetime

from .deferral import execution_active
from .orchestration_runtime import assessment, campaigns, native_graph
from .review_proof import digest


# These receipts describe authority, phase or evidence bookkeeping. Activity
# starts/completions and core observations can include actual product work;
# their action names alone do not establish that the work was administrative.
ADMINISTRATIVE_ACTIONS = frozenset({
    'approve', 'review', 'validate', 'acceptance', 'accept', 'execution-focus',
    'repair-review', 'unblock', 'block', 'reconcile', 'relocate-bindings',
})


def _when(value):
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return result if result.tzinfo is not None else None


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
    dated = [p for p in passed if _when(p['at']) is not None]
    latest = max(dated, key=lambda p: _when(p['at']), default=None)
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
    boundary = _when(latest_core['at']) if latest_core else None
    # Native observations lack wall time/revision, so global ordering against
    # core and continuation events cannot be reconstructed from their attempt.
    boundary_unknown = bool(native_progress) or undated_core
    after, uncertain = [], []
    for record in receipts:
        if boundary is None:
            (uncertain if boundary_unknown else after).append(record)
        else:
            at = _when(record.get('at'))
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
