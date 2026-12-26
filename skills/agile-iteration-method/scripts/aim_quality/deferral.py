# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/deferral.py
"""Execution focus is distinct from an outstanding owner decision.

Deferral never accepts or cancels work, changes frozen scope, renews resources,
or claims that an old candidate is currently ready. Events stay in the sole
product ledger. Supplied authority remains declared provenance.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':')).encode()).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def latest_event(document, identifier):
    return next((e for e in reversed(document.get('deliveryDeferrals', []))
                 if e['deliveryId'] == identifier), None)


def is_deferred(document, delivery):
    identifier = delivery['id'] if isinstance(delivery, dict) else delivery
    if isinstance(delivery, dict) and delivery['status'] == 'completed':
        return False
    event = latest_event(document, identifier)
    return event is not None and event['action'] == 'defer'


def execution_active(document, delivery):
    from .story_work import paused
    return (delivery['status'] not in {'accepted', 'cancelled', 'completed'}
            and not is_deferred(document, delivery) and not paused(document, delivery))


def active_deliveries(document):
    return [d for d in document['deliveries'] if execution_active(document, d)]


def delivery_choices(deliveries):
    return [dict(deliveryId=d['id'], status=d['status'], title=d['title'],
                 storyIds=[s['id'] for s in d['stories']]) for d in deliveries]


def deferred_outcomes(document):
    deferred = {i['id'] for d in document['deliveries'] if is_deferred(document, d)
                for i in d['intents']}
    current = {i['id'] for d in document['deliveries'] if execution_active(document, d)
               for i in d['intents']}
    return deferred - current


def snapshot(delivery):
    return {k: copy.deepcopy(delivery[k]) for k in ('scopeSha256', 'status', 'activityReceipts',
        'productBindings', 'reviewEvidence', 'validationEvidence', 'criterionEvidence',
        'acceptanceSha256', 'approval') if k in delivery}


def context(document, delivery, action, original_request):
    need(action in {'defer', 'resume', 'resume_rework'}, 'Unknown execution-focus action.')
    return dict(operation='execution-focus', action=action, deliveryId=delivery['id'],
        scopeSha256=delivery['scopeSha256'], candidateSha256=digest(snapshot(delivery)),
        productBindingsSha256=digest(delivery.get('productBindings', [])),
        previousEventSha256=digest(latest_event(document, delivery['id'])),
        originalRequest=copy.deepcopy(original_request))


def validate(document):
    seen = set()
    states = {}
    for event in document.get('deliveryDeferrals', []):
        need(isinstance(event, dict) and set(event) == {'version','action','deliveryId','context',
            'contextSha256','requestSha256','reason','authority','candidate','at'},
            'Invalid execution-focus event.')
        need(type(event['version']) is int and event['version'] == 1,
             'Unsupported execution-focus version.')
        need(event['action'] in {'defer','resume','resume_rework'}, 'Invalid execution-focus action.')
        d = next((d for d in document['deliveries'] if d['id'] == event['deliveryId']), None)
        need(d is not None, 'Deferred delivery is missing.')
        c = event['context']
        need(isinstance(c,dict) and set(c) == {'operation','action','deliveryId','scopeSha256',
             'candidateSha256','productBindingsSha256','previousEventSha256','originalRequest'}, 'Invalid execution-focus context.')
        need(c['operation'] == 'execution-focus' and c['action'] == event['action']
             and c['deliveryId'] == d['id'] and c['scopeSha256'] == d['scopeSha256']
             and c['previousEventSha256'] == digest(states.get(d['id']))
             and event['contextSha256'] == digest(c), 'Execution-focus history changed.')
        need(isinstance(event['authority'],dict) and event['authority'].get('kind') == 'user'
             and event['authority'].get('scopeSha256') == event['contextSha256'],
             'Execution focus requires scoped actual human authority.')
        request = dict(deliveryId=d['id'],action=event['action'],originalRequest=c['originalRequest'],
            contextSha256=event['contextSha256'],reason=event['reason'],authority=event['authority'])
        if event['candidate'] is not None:
            candidate = event['candidate']
            need(isinstance(candidate,dict) and set(candidate) == {'kind','commit','files'}
                 and candidate['kind'] == 'git' and isinstance(candidate['commit'],str)
                 and re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}',candidate['commit'])
                 and digest(candidate['files']) == c['productBindingsSha256'],
                 'Deferred candidate does not preserve the original source snapshot.')
            request['candidateCommit'] = event['candidate']['commit']
        need(event['requestSha256'] == digest(request) and event['requestSha256'] not in seen,
             'Execution-focus request changed or duplicated.')
        seen.add(event['requestSha256'])
        previous = states.get(d['id'])
        need((event['action'] == 'defer') == (previous is None or previous['action'] != 'defer'),
             'Execution focus transition has no matching predecessor.')
        states[d['id']] = event
    for identifier, event in states.items():
        if event['action'] != 'defer':
            continue
        d = next(d for d in document['deliveries'] if d['id'] == identifier)
        need(d['status'] in {'acceptance','completed'} and digest(snapshot(dict(d, status='acceptance'))) == event['context']['candidateSha256'],
             'Deferred owner-waiting candidate changed; resume through the supported operation.')
        need(not any(r['status'] == 'running' for r in d.get('activityReceipts', [])),
             'Running work cannot be deferred.')


def apply(document, request, *, bind_request, bind_authority, bind_candidate, change, at):
    required = {'deliveryId','action','originalRequest','contextSha256','reason','authority'}
    need(isinstance(request,dict) and required <= set(request) <= required | {'candidateCommit'},
         'Execution focus requires the exact context and actual request/authority.')
    d = next((d for d in document['deliveries'] if d['id'] == request['deliveryId']), None)
    need(d is not None, 'Execution-focus delivery does not exist.')
    for event in document.get('deliveryDeferrals', []):
        if event['requestSha256'] == digest(request):
            return event, False
    c = context(document,d,request['action'],request['originalRequest'])
    need(digest(c) == request['contextSha256'], 'Execution-focus context changed; reload it.')
    need(isinstance(request['reason'],str) and 0 < len(request['reason'].strip()) <= 2000,
         'A bounded truthful execution-focus reason is required.')
    bind_request(request['originalRequest'])
    need(isinstance(request['authority'],dict) and request['authority'].get('kind') == 'user',
         'Execution focus needs actual human authority.')
    authority = bind_authority(request['authority'],digest(c))
    candidate = None
    if request['action'] == 'defer':
        need(not is_deferred(document,d) and d['status'] == 'acceptance',
             'Only a quiescent owner-waiting candidate can leave execution focus.')
        need(not any(r['status'] == 'running' for r in d.get('activityReceipts', [])),
             'Finish actual running work before deferral.')
        if 'candidateCommit' in request:
            candidate = bind_candidate(d['productBindings'],request['candidateCommit'])
    else:
        need(is_deferred(document,d), 'Resume requires an explicitly deferred delivery.')
        need('candidateCommit' not in request, 'Resume cannot substitute candidate bytes.')
    record = dict(version=1,action=request['action'],deliveryId=d['id'],context=c,
        contextSha256=digest(c),requestSha256=digest(request),reason=request['reason'],
        authority=authority,candidate=candidate,at=at)
    document.setdefault('deliveryDeferrals',[]).append(record)
    if request['action'] == 'resume_rework':
        change(document,'rework',dict(deliveryId=d['id'],reason=request['reason']))
    return record, True


def projection(document):
    return [dict(deliveryId=d['id'],status=d['status'],scopeSha256=d['scopeSha256'],
                 acceptancePending=True,currentReadiness='not_asserted',
                 candidate=copy.deepcopy(latest_event(document,d['id'])['candidate']),
                 reason=latest_event(document,d['id'])['reason'])
            for d in document['deliveries'] if is_deferred(document,d)]
