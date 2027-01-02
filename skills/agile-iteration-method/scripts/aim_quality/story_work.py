# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/story_work.py
"""Story placement and acceptance, independent of host and execution attempts.

The ledger owns requirements and decisions. A move never changes the approved
plan or the worker log. Only the result actually checked is eligible for Done.
"""
from __future__ import annotations

from .deferral import digest


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def text(value):
    need(isinstance(value, str) and value.strip() and len(value) <= 8000,
         'Supply the actual non-empty assessment, decision or note.')
    return value


def owners(document):
    return {s['id']: d for d in document['deliveries'] for s in d['stories']
            if d['status'] != 'cancelled' or any(item['id'] == s['id'] and item['status']=='done'
                and item.get('work',{}).get('deliveryId') == d['id'] for item in document['stories'])}


def unreconciled(document):
    return {sid for config in document.get('backlogConnections', [])
            for sid in config.get('reconciliation', {})}


def check_reconciled(document, ids):
    need(unreconciled(document).isdisjoint(ids), 'Reconcile changed requirements before continuing work.')


def earlier_writers(delivery):
    """Older runtimes could retry stale work before recording the writer's stop."""
    writers = {a["id"] for a in delivery.get("executionPlan", {}).get("activities", [])
               if a["kind"] == "write"}
    seen = set()
    for receipt in reversed(delivery.get("activityReceipts", [])):
        key = receipt["activityId"]
        if key in writers and key in seen and receipt["status"] == "running":
            yield receipt
        seen.add(key)


def running(delivery, sid):
    tasks = {a['id']: a for a in delivery.get('executionPlan', {}).get('activities', [])}
    return any(r['status'] == 'running' and sid in tasks[r['activityId']]['storyIds']
               for r in delivery.get('activityReceipts', []))


def move_token(story, owner, stories):
    """Only changes affecting this card can invalidate a placement request."""
    sid = story['id']
    tasks = {a['id'] for a in owner.get('executionPlan', {}).get('activities', [])
             if sid in a['storyIds']}
    attempts = [(r['activityId'], r['attempt'], r['status'])
                for r in owner.get('activityReceipts', []) if r['activityId'] in tasks]
    dependencies = [stories[key] for key in story.get('dependsOn', [])]
    scope = {k: owner.get(k) for k in ('id', 'scopeSha256', 'status', 'blockedFrom',
                                       'acceptanceSha256', 'activityReworkRevision')}
    return digest([story, scope, dependencies, attempts])


def available(story, delivery):
    return (story['status'] not in ('done', 'draft') and delivery.get('status') not in ('planned', 'completed', 'accepted')
            and delivery.get('blockedFrom') != 'planned'
            and not running(delivery, story['id']))


def waiting(story):
    work = story.get('work', {})
    return (story['status'] == 'acceptance' or
            (work.get('column') == 'review' and 'proof' in work and 'decision' not in work
             and 'technicalMandate' not in work))


def column(story):
    if story['status'] == 'done':
        return 'done'
    signal = story.get('activity', {}).get('status')
    if signal == 'working':
        return 'in_progress'
    if 'work' in story:
        if story['work']['column'] == 'in_progress' and signal in (
                'blocked','failed','interrupted','stale','pending_rework','waiting_review'):
            return 'review' if signal == 'waiting_review' else 'backlog'
        return story['work']['column']
    if story['status'] in ('review', 'validation', 'acceptance') or signal in (
            'waiting_review', 'waiting_validation', 'waiting_owner'):
        return 'review'
    return 'backlog'


def paused(document, delivery):
    if not document.get('stories') or not delivery.get('stories'):
        return False
    ids = {s['id'] for s in delivery['stories']}
    return all(s['status'] == 'done' or s.get('work', {}).get('column') == 'backlog'
               for s in document['stories'] if s['id'] in ids)


def follow_review(story, delivery):
    """Keep handoff notes when a resumed Story reaches integrated review."""
    work = story['work']
    if work['column'] in ('backlog','done') or 'proof' in work or 'decision' in work:
        return
    story['status'] = 'review'
    work['column'] = 'review'
    if delivery['status'] == 'acceptance':
        work.update(proof={'acceptanceSha256':delivery['acceptanceSha256']},
                    sources=delivery['productBindings'])
    work['digest'] = digest({k:v for k,v in work.items() if k != 'digest'})


def validate(story, delivery):
    work = story['work']
    need(set(work) <= {'column','at','note','proof','decision','technicalMandate','sources',
                       'scope','digest','deliveryId'} and work.get('scope') == digest([story['id'], story['revision'],
                       story['acceptanceCriteria'], delivery.get('scopeSha256')])
         and work.get('digest') == digest({k:v for k,v in work.items() if k != 'digest'}),
         'Story work or its requirements changed.')
    expected = {'backlog':'ready', 'in_progress':'in_progress', 'review':'review', 'done':'done'}
    need(work.get('deliveryId') == delivery.get('id'), 'Story work belongs to another delivery.')
    need(expected.get(work.get('column')) == story['status'], 'Story placement disagrees with its status.')
    if story['status'] == 'done':
        need(work.get('proof') and work.get('sources') and
             (work.get('decision') or work.get('technicalMandate')), 'Missing Story acceptance.')
    if 'technicalMandate' in work:
        mandate = work['technicalMandate']
        need(isinstance(mandate, dict) and set(mandate) == {'shipAuto','instruction','storyIds'}
             and mandate['shipAuto'] is True and isinstance(mandate['storyIds'], list)
             and story['id'] in mandate['storyIds'], 'Name explicitly delegated Ship Auto technical Stories.')
        text(mandate['instruction'])
        need(not delivery and not any(p.get('kind') == 'owner_assessment'
            for p in story.get('prerequisites', [])), 'A reserved owner decision requires the owner.')


def check_proof(story, proof, delivery, ids):
    need(isinstance(proof, dict) and set(proof) - {'projectExclusions'} == {'summary','author','reviewer','criteria','sourcePaths'},
         'Supply the checked sources, independent review and criterion results.')
    text(proof['summary'])
    reviewer = text(proof['reviewer'])
    authors = {text(proof['author'])}
    writes = {t['id'] for t in delivery.get('executionPlan', {}).get('activities', []) if t['kind']=='write'}
    authors.update(r['session'] for r in delivery.get('activityReceipts', []) if r['activityId'] in writes)
    need(reviewer not in authors, 'Independent review cannot be by the author.')
    expected = {story['id']+'/'+ac['id'] for ac in story['acceptanceCriteria']}
    results = proof['criteria']
    need(isinstance(results, dict) and expected <= results.keys() and
         all(key.partition('/')[0] in ids for key in results), 'Missing or unrelated criterion results.')
    for key in expected:
        text(results[key])
    return dict(author=proof['author'], reviewer=reviewer, summary=proof['summary'],
                criteria={k: results[k] for k in sorted(expected)},
                **({'projectExclusions':proof['projectExclusions']} if 'projectExclusions' in proof else {}))


def apply(document, command, request, *, bind, verify, now, selection=None):
    finish = command == 'finish'
    optional = {'note', 'decision', 'proof', 'qualityMeasurements'}
    if finish:
        optional.add('reviewedResult')
    else:
        optional.update(('column', 'technicalMandate', 'sourcePaths'))
    need(isinstance(request, dict) and set(request) <= optional | {'storyIds'},
         'Unsupported Story operation.')
    ids = request.get('storyIds')
    need(isinstance(ids, list) and ids and all(isinstance(i,str) for i in ids)
         and len(set(ids)) == len(ids), 'Name distinct Stories for this result.')
    check_reconciled(document, ids)
    target = 'done' if finish else request.get('column')
    need(finish or target in ('backlog','in_progress','review'), 'Use finish for accepted results.')
    need(target in ('done','review') or not set(request).intersection(
        {'proof','decision','sourcePaths','qualityMeasurements'}), 'Only reviewed results take proof or decisions.')
    historical = 'reviewedResult' in request
    if historical:
        need(request['reviewedResult'] is True and 'decision' in request
             and not {'proof','qualityMeasurements'}.intersection(request),
             'Historical acceptance requires an actual decision for the reviewed result.')
    items, deliveries = selection or ({s['id']:s for s in document['stories']}, owners(document))
    touched = {}
    for sid in ids:
        story = items.get(sid)
        d = deliveries.get(sid, {})
        need(story and available(story, d), 'Unknown, draft, planned, finished or actively reserved Story: '+sid)
        need(d.get('status') != 'blocked' or target == 'backlog', 'Resolve the actual blocker before proceeding.')
        work = story.setdefault('work', {})
        work.update(column=target, at=now, scope=digest([sid, story['revision'],
                    story['acceptanceCriteria'], d.get('scopeSha256')]))
        if d:
            work['deliveryId'] = d['id']
        if 'note' in request:
            work['note'] = text(request['note'])
        if 'technicalMandate' in request:
            need(target == 'in_progress' and isinstance(request['technicalMandate'], dict)
                 and request['technicalMandate'].get('storyIds') == ids,
                 'Bind the technical mandate to the selected work when starting.')
            work['technicalMandate'] = request['technicalMandate']
        if 'proof' in request:
            proof = request['proof']
            result = check_proof(story, proof, d, ids)
            sources = bind(proof['sourcePaths'])
            if 'decision' in work and 'decision' not in request:
                need(work['sources'] == sources, 'The previously approved result changed.')
            work.update(proof=result, sources=sources)
        elif 'sourcePaths' in request:
            need('decision' in request and 'proof' not in work, 'Bind the early decision to its reviewed result.')
            work['sources'] = bind(request['sourcePaths'])
        elif target in ('review','done') and 'proof' not in work and d.get('status') == 'acceptance':
            # Existing integrated review is sufficient, including a deferred result.
            if 'decision' in work and 'decision' not in request:
                need(work['sources'] == d['productBindings'], 'The previously approved result changed.')
            work.update(proof={'acceptanceSha256':d['acceptanceSha256']}, sources=d['productBindings'])
        if historical:
            need(work.get('proof') and work.get('sources'), 'No reviewed result to accept.')
            work['proof']['historical'] = True
        if 'decision' in request:
            need(work.get('sources'), 'Identify the product the owner actually saw.')
            work['decision'] = text(request['decision'])
        if finish or 'proof' in request:
            need(work.get('proof') and work.get('sources'), 'Supply reviewed Story evidence before completion.')
            verify(story, d, work, request.get('qualityMeasurements'))
            if finish:
                need(work.get('decision') or work.get('technicalMandate'), 'A real owner decision is required.')
        story['status'] = {'backlog':'ready','in_progress':'in_progress','review':'review','done':'done'}[target]
        work['digest'] = digest({k:v for k,v in work.items() if k != 'digest'})
        validate(story, d)
        if d and finish:
            touched[d['id']] = d
    for d in touched.values():
        if all(items[s['id']]['status'] == 'done' for s in d['stories']):
            need(not any(r['status']=='running' for r in d.get('activityReceipts', [])),
                 'A running activity still owns the delivery.')
            d['status'] = 'completed'
