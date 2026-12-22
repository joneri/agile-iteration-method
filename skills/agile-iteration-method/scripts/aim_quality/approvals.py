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
    links = [link for s in stories for link in s.get('corrects', [])]
    if links:
        item['corrects'] = links
    if operation in {'accept', 'decision-context'}:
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
        handoff = handoffs[identifier]
        deferred = delivery.get('executionDeferred')
        if deferred:
            # A historical, verified candidate still needs its owner. Only a
            # successful explicit resume can assert current readiness again.
            if not (board['valid'] or board.get('immutableEvidenceValid')):
                continue
        elif not handoff['ready']:
            continue
        proof = handoff['evidence'] + delivery['reviewEvidence'] + delivery['validationEvidence']
        result['deliveries'].append(_item(identifier, delivery, delivery['stories'],
            'execution-focus' if deferred else 'accept', delivery['acceptanceSha256'], proof))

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
