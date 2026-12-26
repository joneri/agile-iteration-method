# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/approvals.py
"""Read-only view of individual human decisions. The ledger remains authoritative."""
from __future__ import annotations

from .deferral import digest


def human_decision(delivery, operation):
    owner = delivery.get('deliveryPolicy', {}).get('owner', {})
    return not (owner.get('kind') == 'agent' and operation in owner.get('decisions', []))


def _try_it(delivery):
    # Use supplied, verified opening steps when available. Older approvals
    # can identify a checked artifact without inventing a URL or command.
    if delivery.get('howToTest'):
        return delivery['howToTest']
    paths = [ref['path'] for ref in delivery.get('productBindings', [])]
    if paths:
        return 'Review the checked files in the project: ' + ', '.join(paths[:3])
    return 'Review the supplied evidence against the listed criteria.'


def question(identifier, delivery, stories, scope):
    return dict(deliveryId=identifier, scopeSha256=scope,
                storyIds=[s['id'] for s in stories], howToTest=_try_it(delivery),
                meaning='Acceptance records that this version meets the agreed criteria. '
                        'It marks these Stories done and does not publish or install anything.',
                question=f'Would you like to accept “{delivery["title"]}”, request changes or review it later?',
                choices=['Accept this result', 'Request changes', 'Review later'])


def _item(identifier, delivery, stories, operation, scope, evidence, *, snapshot=None):
    item = dict(deliveryId=identifier, title=delivery['title'], goal=delivery['goal'],
                operation=operation, scopeSha256=scope, deferred=operation == 'execution-focus',
                stories=[dict(id=s['id'], title=s['title'],
                              criteria=[c['text'] for c in s['acceptanceCriteria']]) for s in stories],
                evidence=list(dict.fromkeys(ref['path'] for ref in evidence)))
    if operation == 'execution-focus' and 'revision' in delivery:
        item['revision'] = delivery['revision']
    links = [link for s in stories for link in s.get('corrects', [])]
    if links:
        item['corrects'] = links
    if operation in {'accept', 'decision-context', 'finish'}:
        item['deliveryQuestion'] = question(identifier, delivery, stories, scope)
    # Observation authority covers requirements. The UI must also detect a
    # resubmission of the same requirements with changed evidence.
    item['reviewSha256'] = digest(dict(item=item, snapshot=snapshot, evidence=evidence))
    return item


def observed_pending(story, activities):
    if (not story.get('waitingForOwner') or story['status'] == 'done' or story.get('sourceStale')
            or story.get('correctionLinkWarning') or not all(c['ready'] for c in story.get('corrections', []))):
        return False
    if any(not p['resolved'] and p.get('blocking', True) and p.get('kind') != 'owner_assessment'
           for p in story.get('prerequisites', [])):
        return False
    related = [a for a in activities if story['id'] in a['storyIds']]
    return (any(a['role'] != 'human' for a in related)
            and all(a['status'] == 'completed' or (a['role'] == 'human' and a['status'] in {'pending', 'blocked'})
                    for a in related))


def project(repo, board):
    """Use the same checked handoffs as the Board, once per delivery."""
    result = dict(deliveries=[], plans=[])
    if not board['valid'] or board['observations'].get('issues'):
        result['incomplete'] = True
    handoffs = {h['deliveryId']: h for h in board['ownerHandoffs']}
    verified = set(board.get('verifiedDeliveryIds', []))
    invalid_links = {s['id'] for s in board['stories'] if s.get('correctionLinkWarning')}
    cards = {s['id']:s for s in board['stories']}
    for delivery in board['deliveries']:
        identifier = delivery['id']
        if any(s['id'] in invalid_links for s in delivery['stories']):
            continue
        if delivery['status'] == 'planned' and delivery.get('planApprovalRequested'):
            if human_decision(delivery, 'approve') and (board['valid'] or identifier in verified):
                result['plans'].append(_item(identifier, delivery, delivery['stories'], 'approve',
                                             delivery['scopeSha256'], delivery['planEvidence']))
            continue
        if delivery['status'] != 'acceptance' or not human_decision(delivery, 'accept'):
            continue
        if identifier not in handoffs:
            continue
        handoff = handoffs[identifier]
        deferred = delivery.get('executionDeferred')
        if deferred:
            # Snapshot acceptance and ordinary live resumption have distinct scopes.
            if not (board['valid'] or board.get('immutableEvidenceValid')):
                continue
        elif not handoff['ready']:
            continue
        proof = handoff['evidence'] + delivery['reviewEvidence'] + delivery['validationEvidence']
        remaining = [s for s in delivery['stories'] if cards[s['id']].get('waitingForOwner')
                     and ('work' not in cards[s['id']] or 'acceptanceSha256' in
                          cards[s['id']]['work'].get('proof',{}))]
        if not remaining:
            continue
        partial = len(remaining) != len(delivery['stories']) or any('work' in cards[s['id']] for s in remaining)
        operation = 'finish' if partial else 'execution-focus' if deferred else 'accept'
        result['deliveries'].append(_item(identifier, delivery, remaining, operation,
                                          delivery['acceptanceSha256'], proof))

    from aim_observations import decision_context
    for entry in board['observations']['entries']:
        graph = entry['graph']
        identifier = graph['deliveryId']
        if (entry['reportedState'] != 'awaiting_owner' or entry['stale']
                or not human_decision(entry, 'accept')):
            continue
        pending = [s for s in entry['stories'] if observed_pending(s, graph['activities'])]
        if not pending:
            continue
        try:
            context = decision_context(repo, dict(deliveryId=identifier, storyIds=[s['id'] for s in pending]))
            if context['storeSha256'] != board['observations']['storeSha256']:
                result['incomplete'] = True
                continue
        except (ValueError, OSError, KeyError, TypeError):
            result['incomplete'] = True
            continue
        result['deliveries'].append(_item(identifier, graph, pending, 'decision-context',
            context['scopeSha256'], [ref for s in pending for ref in s['evidence']], snapshot=entry['id']))
    for item in result['deliveries']:
        handoff = handoffs[item['deliveryId']]
        if handoff['corrections']:
            item['corrections'] = handoff['corrections']
        prior = [p for p in handoff['priorDecisions'] if p['decisionId']]
        if prior:
            item['priorDecisions'] = prior
        if prior or handoff['corrections']:
            item['reviewSha256'] = digest(item)
    for story in board['stories']:
        work = story.get('work', {})
        if (story.get('waitingForOwner') and work.get('proof') and not story.get('readOnly')
                and 'acceptanceSha256' not in work['proof'] and not story.get('correctionLinkWarning')
                and all(c['ready'] for c in story.get('corrections', []))):
            description = dict(title=story['title'], goal=story['need'], productBindings=work['sources'])
            item = _item(story['id'], description, [story], 'finish', work['digest'], work['sources'])
            item['deliveryQuestion'] = question(story['id'], description, [story], work['digest'])
            result['deliveries'].append(item)
    return result


def select(overview, identifier, review_sha=None):
    matches = [item for item in overview['deliveries'] + overview['plans']
               if item['deliveryId'] == identifier]
    if len(matches) != 1:
        raise ValueError('No single pending human decision for this delivery. Refresh /aim approvals.')
    item = matches[0]
    if review_sha is not None and review_sha != item['reviewSha256']:
        raise ValueError('Decision scope or evidence changed. Refresh /aim approvals and review this result again.')
    return dict(selected=item, readOnly=True)


def footer(overview, presented=()):
    """Omit results already presented in this response and every plan request."""
    items = [item for item in overview['deliveries'] if item['deliveryId'] not in presented]
    count = len(items)
    if not count:
        return dict(count=0)
    noun = 'delivery' if count == 1 else 'deliveries'
    deferred = sum(item['deferred'] for item in items)
    state = f'awaiting your review ({deferred} deferred)' if deferred else 'ready for your review'
    return dict(count=count, message=f'You also have {count} {noun} {state}. '
                'Use /aim approvals or /aim ui when convenient.')


def observation_receipt(repo, entry, result):
    """Surface only a new, current handoff. Never turn a saved import into a failed write."""
    from aim_stories import project_story_board
    try:
        board = project_story_board(repo)
        if board['observations']['storeSha256'] != result['storeSha256']:
            return
        item = select(board['approvals'], entry['deliveryId'])['selected']
        result['deliveryQuestion'] = item['deliveryQuestion']
        reminder = footer(board['approvals'], [entry['deliveryId']])
        if reminder['count']:
            result['deliveryReminder'] = reminder
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return


def receipt_reminder(repo, command, request, result, read_board):
    """An informational follow-up read can never invalidate a committed write."""
    try:
        from aim_observations import FILE
        record = result.get('continuation', {})
        action = record.get('action', command)
        if result.get('idempotent') or not ('deliveryQuestion' in result or action in {'acceptance', 'accept'}
                or (action == 'validate' and 'acceptance' in request.get('input', request))):
            return
        target = record.get('deliveryId', request.get('deliveryId'))
        if not any(d['status'] == 'acceptance' and d['id'] != target and human_decision(d, 'accept')
                   for d in result['document']['deliveries']) and not (repo / FILE).exists():
            return
        reminder = footer(read_board(repo)['approvals'], [target])
        if reminder['count']:
            result['deliveryReminder'] = reminder
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return


def revision_summary(repo, delivery, event):
    """Describe checkout drift without running Git on every board refresh."""
    from pathlib import Path
    from .files import fingerprint
    try:
        same = all(fingerprint(Path(repo), ref['path']) == ref for ref in delivery['productBindings'])
    except (OSError, ValueError):
        same = False
    return dict(commit=(event['candidate'] or {}).get('commit'), checkout='matches' if same else 'changed')


def revision_scope(delivery, event, commit):
    """Bind the owner to one deferral and one full commit, even for identical trees."""
    import re
    if (not event or event['action'] != 'defer' or not human_decision(delivery, 'accept')
            or not isinstance(commit, str) or not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', commit)):
        raise ValueError('Select one deferred human decision and an exact Git commit.')
    if event['candidate'] and event['candidate']['commit'] != commit:
        raise ValueError('Selected commit differs from the pinned review.')
    return dict(operation='accept-revision', deliveryId=delivery['id'], candidateCommit=commit,
                acceptanceSha256=delivery['acceptanceSha256'], deferralSha256=digest(event))


def revision_record(scope, source):
    return dict(version=1, scope=scope, scopeSha256=digest(scope), originalRequest=source,
                meaning='Accepted only the reviewed Git revision. Later changes remain outside this decision.')


def verify_revision_record(document, delivery, record):
    """The resume and acceptance must share one immutable decision."""
    if not isinstance(record, dict) or not isinstance(record.get('scope'), dict):
        raise ValueError('Invalid historical decision record.')
    events = [e for e in document.get('deliveryDeferrals', []) if e['deliveryId'] == delivery['id']]
    if len(events) < 2 or events[-1]['action'] != 'resume':
        raise ValueError('Missing historical acceptance event.')
    last = events[-1]
    scope = revision_scope(delivery, events[-2], record['scope'].get('candidateCommit'))
    if (record != revision_record(scope, last['context']['originalRequest'])
            or any(last['authority'][k] != record['originalRequest'][k] for k in ('path','sha256'))
            or last['context']['candidateSha256'] != events[-2]['context']['candidateSha256']):
        raise ValueError('Historical decision differs from its recorded revision or scope.')
    return scope['candidateCommit']


def prior_evidence(*records):
    """Collect artifact identities from this delivery, including retired attempts."""
    pending = list(records)
    seen = set()
    while pending:
        item = pending.pop()
        if isinstance(item, list):
            pending.extend(item)
        elif isinstance(item, dict):
            if (isinstance(item.get('sha256'), str) and
                    isinstance(item.get('path'), str) and item['path'].startswith('.aim/')):
                seen.add(item['sha256'])
            pending.extend(item.values())
    return seen


def recheck_scope(delivery, event, report, ref, source, *, verify_refs, prior_artifacts=()):
    """Bind a new observation to the exact deferred requirements, preserving old proof."""
    import re
    from .deferral import need
    need(event and event['action'] == 'defer' and human_decision(delivery, 'accept'),
         'Select a deferred delivery requiring a human decision.')
    need(isinstance(report, dict) and set(report) == {
        'version', 'deliveryId', 'acceptanceSha256', 'commit', 'sources', 'criteria', 'limitations'}
        and type(report['version']) is int and report['version'] == 1,
        'Expected a version 1 recheck report.')
    need(report['deliveryId'] == delivery['id'] and report['acceptanceSha256'] == delivery['acceptanceSha256'],
         'Recheck belongs to a different delivery or acceptance scope.')
    commit = report['commit']
    original = (event['candidate'] or {}).get('commit')
    need(isinstance(commit, str) and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', commit)
         and commit != original, 'Identify the full later Git commit, distinct from the original pin.')
    need(isinstance(report['limitations'], list) and all(isinstance(x, str) and x.strip()
         for x in report['limitations']), 'List known recheck limitations explicitly.')
    sources = report['sources']
    need(isinstance(sources, list) and all(isinstance(s, dict) and set(s) == {'path', 'sha256'}
         and isinstance(s['path'], str) and isinstance(s['sha256'], str)
         and re.fullmatch('[0-9a-f]{64}', s['sha256']) for s in sources), 'Invalid rechecked sources.')
    paths = {s['path'] for s in sources}
    need(len(paths) == len(sources) and {s['path'] for s in delivery['productBindings']} <= paths,
         'Cover every original product path exactly once in the later revision.')
    expected = {(s['id'], c['id']) for s in delivery['stories'] for c in s['acceptanceCriteria']}
    rows = report['criteria']
    need(isinstance(rows, list) and len(rows) == len(expected) > 0, 'Recheck every original criterion.')
    # A report must point to actual recheck evidence, not recycle a decision or original validation.
    prior = {r['sha256'] for key in ('reviewEvidence','validationEvidence','qualityMeasurements')
             for r in delivery.get(key, [])}
    prior.update(r['sha256'] for row in delivery['criterionEvidence'] for r in row['evidence'])
    prior.update([ref['sha256'], source['sha256']])
    prior.update(prior_artifacts)
    for row in rows:
        need(isinstance(row, dict) and set(row) == {'storyId','criterionId','result','observation','evidence'}
             and isinstance(row['storyId'], str) and isinstance(row['criterionId'], str)
             and (row['storyId'], row['criterionId']) in expected, 'Unknown or duplicate rechecked criterion.')
        expected.remove((row['storyId'], row['criterionId']))
        need(row['result'] == 'met' and isinstance(row['observation'], str) and row['observation'].strip(),
             'Every criterion needs a successful recheck and a concrete observation.')
        refs = verify_refs(row['evidence'])
        need(any(r['sha256'] not in prior for r in refs),
             f"Attach new evidence for {row['storyId']}/{row['criterionId']}. "
             "One fresh test run can cover several criteria.")
    return dict(operation='accept-recheck', deliveryId=delivery['id'], acceptanceSha256=delivery['acceptanceSha256'],
                deferralSha256=digest(event), originalCommit=original, commit=commit, recheck=ref, originalRequest=source)


def recheck_record(scope):
    return dict(version=1, scope=scope, scopeSha256=digest(scope),
                meaning='The owner accepted the original requirements based on the later recheck. '
                        'This does not certify the original build or approve unrelated changes.')


def recheck_summary(scope):
    return {k: scope[k] for k in ('originalCommit', 'commit', 'recheck', 'review', 'originalRequest')}
