# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/scheduling.py
"""Propose simultaneous Native work using the real activity transition in memory.

Free slots are supplied by the host after its own resource checks. The ledger
continues to enforce each delivery's worker ceiling, claims and shared budgets.
A projection neither authenticates a worker nor reserves a slot.
"""
from __future__ import annotations

import copy
import os
from uuid import UUID
from graphlib import TopologicalSorter
from pathlib import Path

from .deferral import execution_active
from .graph import project_graph
from .orchestration_runtime import native_graph
from .review_proof import is_review_task


def _depths(tasks):
    """Prefer work that unlocks the longest remaining chain, with stable ties."""
    edges = {task['id']: task['dependsOn'] for task in tasks}
    depth = dict.fromkeys(edges, 0)
    for key in reversed(list(TopologicalSorter(edges).static_order())):
        for parent in edges[key]:
            depth[parent] = max(depth[parent], depth[key] + 1)
    return depth


def _choices(selections):
    if selections is not None and not isinstance(selections, list):
        raise ValueError('Supply model selections as a list.')
    choices = {}
    for item in selections or []:
        if (not isinstance(item, dict) or set(item) != {'deliveryId', 'activityId', 'modelSelection'}
                or not isinstance(item['modelSelection'], dict)):
            raise ValueError('Each selection needs deliveryId, activityId and modelSelection.')
        key = (item['deliveryId'], item['activityId'])
        if not all(isinstance(k, str) and k for k in key) or key in choices:
            raise ValueError('Supply one selection per named activity.')
        choices[key] = item['modelSelection']
    return choices


def host_caller(caller, coordinator):
    """Use the host identity for Codex thread IDs. Preserve symbolic legacy adapters."""
    try:
        UUID(coordinator)
        UUID(os.environ.get('CODEX_THREAD_ID'))
    except (ValueError, TypeError, AttributeError):
        return caller
    return os.environ['CODEX_THREAD_ID']


def schedule(repo, *, slots, delivery_ids=None, selections=None, caller=None, routing=None, meter=None, host=None):
    """Compute a greedy next wave. Recompute after starts, completions or host changes."""
    # Lazy import keeps this usable from the Story CLI without a circular import.
    from aim_stories import (_change, _verification_cache, _finish_verification,
                             _ref, load, validate_document, verify_evidence)

    if type(slots) is not int or slots < 0:
        raise ValueError('slots must be the nonnegative number of additional available workers.')
    repo = Path(repo).resolve()
    document, token = load(repo, check_evidence=False)
    if caller is not None and not caller.strip():
        raise ValueError('Supply the actual calling session.')
    choices = _choices(selections)
    relay = []
    deliveries = {d['id']: d for d in document['deliveries']}
    if delivery_ids is not None:
        if (not isinstance(delivery_ids, (list, tuple))
                or any(not isinstance(k, str) or k not in deliveries for k in delivery_ids)
                or len(delivery_ids) != len(set(delivery_ids))):
            raise ValueError('Select distinct existing delivery IDs.')
        deliveries = {k: deliveries[k] for k in delivery_ids}

    if host is not None and (len(deliveries) != 1 or not caller or not isinstance(host, dict)):
        raise ValueError('Scope live host observations to one delivery and its coordinator.')
    ready, waiting, running, candidates = [], [], [], []
    busy = {r['session'] for d in document['deliveries'] if execution_active(document, d)
            for r in d.get('activityReceipts', [])
            if r['status'] == 'running'}
    identities = {r['session'] for d in document['deliveries'] for r in d.get('activityReceipts', [])}
    identities.update(d.get('orchestrationActivation', {}).get('coordinatorSession') for d in document['deliveries'])
    preview_id = 0
    cache = _verification_cache(document)
    for key, delivery in deliveries.items():
        if not execution_active(document, delivery) or not native_graph(delivery):
            continue
        activation = delivery.get('orchestrationActivation', {})
        actual = host_caller(caller, activation.get('coordinatorSession'))
        if actual is not None and activation and actual != activation['coordinatorSession']:
            relay.append(key)
            continue
        if delivery['status'] != 'in_progress':
            waiting.append(dict(deliveryId=key, status=delivery['status'],
                                reason='Only approved work in progress can start activities.'))
            if delivery['status'] != 'blocked':
                continue
        try:
            graph = project_graph(repo, document, token, key,
                                  check_reference=lambda ref: _ref(repo, ref, product=True, cache=cache))
        except (OSError, ValueError) as exc:
            waiting.append(dict(deliveryId=key, reason=str(exc)))
            continue
        depths = _depths(graph['activities'])
        for task in graph['activities']:
            if task['status'] == 'completed':
                continue
            assignment = task['assignment']
            row = {k: assignment[k] for k in ('deliveryId', 'activityId', 'storyIds', 'paths',
                                               'dependsOn', 'coordinatorSession', 'actionKey')}
            row.update(kind=task['kind'], role=task['role'], scopeSha256=delivery['scopeSha256'])
            if task['id'] in graph['runningIds']:
                running.append(dict(row, liveness=task["liveness"], session=task['session'], attempt=task['attempt'],
                                    stage=assignment.get('stage'), status=task['status'], reason=task['reason']))
                continue
            if delivery['status'] != 'in_progress':
                continue
            if (task['id'] not in graph['readyIds'] + graph['retryIds']
                    or task.get('proofOnlyStale')):
                waiting.append(dict(row, reason=task.get('nativeBlocker') or task['reason']))
                continue
            row['retry'] = task['id'] in graph['retryIds']
            row['requiresIndependentReviewer'] = is_review_task(task)
            row['delegationAllowed'] = delivery['executionPlan']['delegationAllowed']
            candidates.append((depths[task['id']], row))

    # Each accepted simulation changes subsequent projections. Independent
    # dispatch checks against the original ledger could spend the last grant
    # twice, or assign the same path to different active deliveries.
    planned = planned_review = 0
    preview = document
    for _, row in sorted(candidates, key=lambda pair: -pair[0]):
        key, activity = row['deliveryId'], row['activityId']
        actor = row['coordinatorSession']
        if len(ready) >= slots:
            waiting.append(dict(row, reason='No free host slots remain in this wave.'))
            continue
        if not row['delegationAllowed'] and actor in busy:
            waiting.append(dict(row, reason='The assigned coordinator already has active work.'))
            continue
        # A child's simulated session must never qualify for the coordinator's
        # model-pool exemption, even if the actual actor is called preview-0.
        session = actor
        if row['delegationAllowed']:
            while f'preview-{preview_id}' in identities or f'preview-{preview_id}' == actor:
                preview_id += 1
            session = f'preview-{preview_id}'
            preview_id += 1
        request = dict(deliveryId=key, activityId=activity, coordinatorSession=actor,
                       status='running', session=session, actionKey=row['actionKey'])
        if (key, activity) in choices:
            request['modelSelection'] = choices[key, activity]
        try:
            if routing is not None:
                from .routing import for_activity
                current = next(d for d in preview['deliveries'] if d['id']==key)
                decision = for_activity(routing, current, row)
                request['modelSelection'] = row['modelSelection'] = decision.pop('modelSelection')
                row['modelAdvice'] = decision
            if host is not None:
                from .host_execution import select
                if activity not in host:
                    raise ValueError('Check host capabilities for this assignment.')
                current = next(d for d in preview['deliveries'] if d['id']==key)
                facts = host[activity]
                if (isinstance(facts, dict) and 'needs' not in facts and row['kind'] == 'write'
                        and (slots > 1 or running) and len(candidates) + len(running) > 1
                        and current['executionPlan'].get('parallelBenefit')
                        and all(isinstance(v, dict) and 'needs' not in v for v in host.values())):
                    facts = dict(facts, needs=['overlap'])
                choice = select(current, row, request, facts)
                if choice['mode'] in ('current', 'background'):
                    if actor in busy:
                        raise ValueError('The coordinator is occupied. Wait for sequential work.')
                    request['session'] = actor
                request['host'] = facts
                row['host'] = dict(facts, selected=[choice['mode'], choice['workspace']])
            if meter and 'allocation' in meter:
                from .usage import allocate_start
                from fractions import Fraction
                role = 'review' if row['requiresIndependentReviewer'] else 'development'
                estimate = request.get('modelSelection',{}).get('estimatedCost')
                budget = allocate_start(meter,role,estimate,planned=planned,planned_review=planned_review)
            candidate = copy.deepcopy(preview)
            execution = _change(repo, candidate, 'activity', request, cache=cache, scheduling=True, host_meter=meter)
            if execution:
                row['execution'] = execution
            validate_document(candidate)
            verify_evidence(repo, candidate, cache=cache, live_id=key)
        except (OSError, ValueError) as exc:
            waiting.append(dict(row, reason=str(exc)))
            continue
        from .sizing import assignment_packages
        projected = next(d for d in candidate['deliveries'] if d['id']==key)
        packages = assignment_packages(projected, projected['activityReceipts'][-1])
        if packages:
            row['workPackages'] = packages
        if meter and 'allocation' in meter:
            planned += Fraction(budget['estimate'])
            if role=='review':
                planned_review += Fraction(budget['estimate'])
        preview = candidate
        if request['session'] == actor:
            busy.add(actor)
        ready.append(row)
    _finish_verification(repo, cache)
    return dict(storeSha256=token, **(dict(relayOnly=relay) if relay else {}), ready=ready, waiting=waiting, running=running,
                slots=slots, authorityGranted=False, committed=False,
                nextStep='Relay only. No polling or dispatch.' if relay and not ready and not running else
                         'Check the actual assignment, session, model and cost. Record each activity '
                         'start with the latest digest before dispatch. Recompute after each change.')
