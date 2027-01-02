# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_byob_connected.py
"""Portable, data-only backlog contract. The host owns authentication and tool calls."""
from __future__ import annotations

import copy
from pathlib import Path
import re
from urllib.parse import urlsplit

import aim_byob as byob
import aim_stories as ledger
from aim_byob_mapping import discover, extract, validate_mapping
from aim_stories import digest, fields, require, text


CAPABILITIES = {'list', 'read', 'create', 'update', 'transition', 'comment'}
COMMON = ('op', 'connection', 'source', 'capabilities')
ARGS = {
    'discover': ('samples', 'mapping', 'origin', 'statusMapping'),
    'list': ('rows',), 'read': ('row',), 'pull': ('row', 'requirements', 'keepScope'),
    'create': ('storyId',), 'update': ('storyId', 'row', 'title', 'body', 'requirements'),
    'push': ('storyId', 'row'), 'transition': ('storyId', 'row'),
    'comment': ('storyId', 'row', 'summary'),
    'verify': ('operationId', 'row', 'comments'),
    'status': (),
    'cancel': ('operationId', 'row', 'reason', 'notApplied', 'comments', 'rows', 'complete'),
}
CONFIG = ('connection', 'source', 'origin', 'mapping', 'capabilities', 'statusMapping')


def scope(data):
    name = text(data['connection'], 'Connection', 120)
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', name), 'Use a stable connection slug.')
    return name, text(data['source'], 'Source', 512)


def capabilities(values):
    require(isinstance(values, list) and all(isinstance(v, str) and v in CAPABILITIES for v in values)
            and 'read' in values, 'Supply observed capabilities including read.')
    return set(values)


def origin(value):
    require(isinstance(value, str) and re.fullmatch(r'https://[a-z0-9][a-z0-9.-]*(?::[0-9]+)?', value)
            and urlsplit(value).port != 443, 'Expected a canonical HTTPS origin without credentials.')
    return value


def validate_item(item):
    fields(item, byob.SNAPSHOT + ('connection', 'origin'))
    scope(item)
    for k in ('uid', 'key', 'title', 'revision', 'state'):
        text(item[k], k)
    require(isinstance(item['body'], str), 'Expected a description.')
    base = origin(item['origin'])
    url = item['url']
    require(isinstance(url, str) and (not url or (url.startswith(base + '/')
            and not re.search(r'[\s\x00-\x1f\x7f-\x9f\\<>"]', url)
            and urlsplit(url).netloc == urlsplit(base).netloc)), 'Unexpected connected item URL.')


def item_from(row, config):
    item = extract(row, config['mapping'])
    require(item.get('source', config['source']) == config['source'], 'Wrong source.')
    item.update(provider='connected', **byob.pick(config, ('source', 'connection', 'origin')))
    validate_item(item)
    return item


def validate_config(config):
    scope(config)
    origin(config['origin'])
    validate_mapping(config['mapping'])
    capabilities(config['capabilities'])
    states = config['statusMapping']
    require(isinstance(states, dict) and states.keys() <= dict(ledger.COLUMNS).keys(), 'Invalid status mapping.')
    for state in states.values():
        text(state, 'State')
    require('done' not in states or list(states.values()).count(states['done']) == 1,
            'Done must have a distinct external state.')


def intent_id(entry):
    # 5.7.0 used the intent itself as the operation ID.
    return digest([entry['storyId'], entry['storyRevision'], entry['action'], entry['requirements']])


def operation_id(entry):
    intent = intent_id(entry)
    return digest([intent, entry['attempt']]) if 'attempt' in entry else intent


def unstarted(document, story):
    return (story['status'] in ('draft', 'ready') and not story.get('work')
            and story['id'] not in ledger.story_work.owners(document))


def validate_connections(document):
    configs = {}
    stories = {s['id']: s for s in document['stories']}
    linked = {link['storyId']: link for link in document.get('backlogLinks', [])
              if link.get('provider') == 'connected'}
    reserved = set()
    for config in document.get('backlogConnections', []):
        fields(config, CONFIG + ('pending', 'receipts'), ('reconciliation', 'scopeDecisions'))
        validate_config(config)
        key = scope(config)
        require(key not in configs, 'Duplicate connection.')
        configs[key] = config
        pending, receipts = config['pending'], config['receipts']
        require(isinstance(pending, dict) and isinstance(receipts, dict), 'Invalid operation journal.')
        conflicts = config.get('reconciliation', {})
        decisions = config.get('scopeDecisions', {})
        require(isinstance(conflicts, dict) and isinstance(decisions, dict), 'Invalid reconciliation records.')
        for sid, record in decisions.items():
            fields(record, ('uid', 'revision', 'storyRevision', 'decision'))
            require(sid in stories and sid in linked and scope(linked[sid]) == key
                    and record['uid'] == linked[sid]['uid'] and type(record['storyRevision']) is int
                    and 0 < record['storyRevision'] <= stories[sid]['revision'], 'Invalid scope decision.')
            for field in ('uid', 'revision', 'decision'):
                text(record[field], field)
        for sid, conflict in conflicts.items():
            fields(conflict, ('revision', 'baseRevision', 'content'))
            require(sid in stories and sid not in reserved and sid in linked and scope(linked[sid]) == key,
                    'Invalid reconciliation target.')
            text(conflict['revision'], 'Revision')
            text(conflict['baseRevision'], 'Reserved revision')
            require(re.fullmatch('[a-f0-9]{64}', text(conflict['content'], 'Content')),
                    'Invalid reconciliation content.')
            reserved.add(sid)
        for op_id, entry in pending.items():
            fields(entry, ('storyId', 'action', 'storyRevision', 'operationId', 'requirements'), ('attempt',))
            if 'attempt' in entry:
                require(type(entry['attempt']) is int and 0 <= entry['attempt'] <= document['revision'],
                        'Invalid operation attempt.')
            action = entry['action']
            sid = entry['storyId']
            require(sid in stories and sid not in reserved and stories[sid]['revision'] == entry['storyRevision'],
                    'Resolve the pending operation before changing requirements.')
            reserved.add(sid)
            if action['op'] == 'update':
                require(unstarted(document, stories[sid]),
                        'Resolve the pending update before starting work.')
            if action['op'] == 'create':
                require(not any(l['storyId'] == sid for l in document.get('backlogLinks', [])), 'Pending creation.')
            require(op_id == entry['operationId'] and op_id not in receipts and entry['storyId'] in stories
                    and scope(action) == key and action['op'] in ('create', 'update', 'comment', 'transition')
                    and op_id == operation_id(entry),
                    'Invalid pending operation.')
        for op_id, receipt in receipts.items():
            fields(receipt, ('storyId', 'uid', 'revision', 'op', 'marker', 'observed'), ('intent',))
            if 'intent' in receipt:
                require(re.fullmatch('[a-f0-9]{64}', text(receipt['intent'], 'Intent')), 'Invalid receipt intent.')
            require(re.fullmatch('[a-f0-9]{64}', op_id) and receipt['storyId'] in stories,
                    'Invalid operation receipt.')
    for link in document.get('backlogLinks', []):
        if link.get('provider') == 'connected':
            require(scope(link) in configs and configs[scope(link)]['origin'] == link['origin'],
                    'Missing or changed connection.')


def calibration(document, req, config):
    samples = req.get('samples', [])
    require(isinstance(samples, list), 'Supply samples as an array.')
    result = (discover(samples, mapping=req.get('mapping')) if samples else
              dict(mapping=validate_mapping(req['mapping']), missing=[], ambiguous={}))
    if result['missing'] or result['ambiguous']:
        return dict(result, ready=False)
    new = dict(connection=req['connection'], source=req['source'], origin=req['origin'],
               capabilities=sorted(capabilities(req['capabilities'])), mapping=result['mapping'],
               statusMapping=req.get('statusMapping', {}), pending={}, receipts={})
    validate_config(new)
    for sample in samples:
        item_from(sample, new)
    if config:
        require(not config.get('reconciliation'), 'Reconcile changed requirements before rediscovery.')
        require(config['origin'] == new['origin'] and not config['pending'],
                'Resolve outstanding operations and keep the original origin.')
        new['receipts'] = config['receipts']
        config.update(new)
    else:
        document.setdefault('backlogConnections', []).append(new)
    return dict(result, ready=True, configuration=byob.pick(new, CONFIG))


def verified(document, req, config, item):
    op_id = req['operationId']
    receipt = config['receipts'].get(op_id)
    if receipt:
        require(receipt['observed'] == digest([item, req.get('comments')]),
                'This receipt covers an earlier observation. Read the current item.')
        return dict(receipt, verified=True, replay=True, operationId=op_id)
    entry = config['pending'].get(op_id)
    require(entry, 'No matching dispatch.')
    action, sid = entry['action'], entry['storyId']
    op = action['op']
    story = ledger._by_id(document, 'stories', sid)
    require(story['revision'] == entry['storyRevision'], 'Local requirements changed after dispatch.')
    if op != 'create':
        link = byob.find_link(document, item)
        require(link and link['storyId'] == sid and item['uid'] == action['uid']
                and item['key'] == action['key'], 'Read back the exact linked item.')
        if op != 'update':
            require(byob.same_requirements(link, item), 'Remote requirements changed.')
    if 'state' in action:
        require(item['state'] == action['state'], 'Remote state not confirmed.')
    if op in ('create', 'update'):
        # On create merge checks the generated compact and paragraph-separated
        # task lists, then retains the exact readback for all subsequent checks.
        if op == 'update':
            require(byob.same_requirements(action, item), 'Remote content not confirmed.')
        byob.merge(document, dict(item=item, bind=sid if op == 'create' else None,
                                  mapping=entry['requirements']))
    if op == 'comment':
        comments = req.get('comments')
        require(isinstance(comments, list) and all(isinstance(c, str) for c in comments)
                and sum(action['marker'] in c for c in comments) == 1
                and any(byob.same_body(c, action['body']) for c in comments),
                'Verify one exact comment on this item.')
    receipt = dict(storyId=sid, uid=item['uid'], revision=item['revision'], op=op,
                   marker=action.get('marker'), observed=digest([item, req.get('comments')]),
                   intent=intent_id(entry))
    config['receipts'][op_id] = receipt
    del config['pending'][op_id]
    return dict(receipt, verified=True, operationId=op_id)


def plan_action(document, req, config, allowed, story, item, column):
    op, sid = req['op'], story['id']
    base = byob.pick(config, ('connection', 'source'))
    states = config['statusMapping']
    if op == 'create':
        require(not any(l['storyId'] == sid for l in document.get('backlogLinks', [])), 'Already linked.')
        body = byob.publication(story, ('connected', *scope(config)), config['source'])
        action = dict(base, op=op, title=story['title'], body=body, marker=body.splitlines()[-1])
        if 'backlog' in states:
            action['state'] = states['backlog']
        return action
    link = byob.find_link(document, item)
    require(link and link['storyId'] == sid, 'Read the linked item from the selected source.')
    require(story['revision'] == link['storyRevision'] and byob.same_requirements(link, item),
            'Changed requirements. Reconcile before publishing.')
    base.update(byob.pick(item, ('uid', 'key', 'revision')))
    if op == 'update':
        require(unstarted(document, story),
                'Cannot update active or completed requirements.')
        proposed = dict(item, title=text(req['title'], 'Title'), body=req['body'])
        validate_item(proposed)
        if byob.same_requirements(proposed, item):
            return None
        # Exercise the real frozen-scope, readiness and schema checks before any remote write.
        trial = copy.deepcopy(document)
        byob.merge(trial, dict(item=proposed, mapping=req.get('requirements')))
        ledger.validate_document(trial)
        return dict(base, op=op, title=proposed['title'], body=proposed['body'])
    if op in ('push', 'transition'):
        target = states.get(column)
        require(column == 'done' or item['state'] != states.get('done'),
                'Externally finished item. Reconcile before publishing.')
        if target == item['state']:
            return None
        if target and 'transition' in allowed:
            return dict(base, op='transition', state=target)
        if op == 'transition':
            return None
    message = (text(req['summary'], 'Summary') if op == 'comment' else
               f"AIM · {sid} · {dict(ledger.COLUMNS)[column]}")
    marker = '[AIM:' + digest([scope(config), item['uid'], story, column, message]) + ']'
    return dict(base, op='comment', body=message+'\n\n'+marker, marker=marker)


def content_id(item):
    return digest([item['title'], item['body'].replace('\r\n', '\n').rstrip()])


def cancel(document, config, req):
    # A transport error alone cannot distinguish a lost response from a failed write.
    op_id = req['operationId']
    entry = config['pending'].get(op_id)
    require(entry and req.get('notApplied') is True and text(req.get('reason'), 'Non-write evidence'),
            'Confirm a definite non-write before clearing a pending operation.')
    action = entry['action']
    sid = entry['storyId']
    changed = False
    if action['op'] == 'create':
        require(req.get('complete') is True and isinstance(req.get('rows'), list)
                and not any(action['marker'] in item_from(r, config)['body'] for r in req['rows']),
                'Reconcile the marker against the complete destination first.')
    else:
        item = item_from(req['row'], config)
        require(all(item[k] == action[k] for k in ('uid', 'key')), 'Remote identity changed.')
        link = byob.find_link(document, item)
        require(link and link['storyId'] == sid, 'Read the exact linked item.')
        changed = not byob.same_requirements(link, item)
        if action['op'] == 'comment':
            require(req.get('complete') is True and isinstance(req.get('comments'), list)
                    and all(isinstance(c, str) and action['marker'] not in c for c in req['comments']),
                    'Check the complete discussion for the operation marker.')
        if action['op'] == 'transition' and not changed:
            require(item['state'] != action['state'], 'Verify the completed transition.')
        if action['op'] == 'update':
            require(not byob.same_requirements(action, item), 'Verify the completed update.')
        if changed:
            # Replace the reservation under the same lock. A saved move must
            # not be able to start the old requirements between cancel and pull.
            config.setdefault('reconciliation', {})[sid] = dict(
                revision=item['revision'], baseRevision=action['revision'],
                content=content_id(item))
    del config['pending'][op_id]
    return dict(cancelled=op_id, storyId=sid, requirementsChanged=changed)


def pull(document, config, req, item):
    link = byob.find_link(document, item)
    conflicts = config.get('reconciliation', {})
    conflict = conflicts.get(link['storyId']) if link else None
    if conflict:
        # Revisions are opaque. Reject known old snapshots, including a
        # re-preview of the old mapping which merge would treat as a no-op.
        revision = item['revision']
        if revision == conflict['revision']:
            fresh = content_id(item) == conflict['content']
        else:
            fresh = revision not in (conflict['baseRevision'], link['revision'])
        require(fresh, 'Stale observation. Read the current item before reconciliation.')
    if 'keepScope' in req:
        require(conflict and 'requirements' not in req,
                'Only a frozen scope can be retained during reconciliation.')
        decision = text(req['keepScope'], 'Owner decision')
        sid = link['storyId']
        story = ledger._by_id(document, 'stories', sid)
        require(not unstarted(document, story), 'Only a frozen scope can be retained during reconciliation.')
        require(story['revision'] == link['storyRevision'], 'Reconcile the local scope first.')
        config.setdefault('scopeDecisions', {})[sid] = dict(
            uid=item['uid'], revision=item['revision'], storyRevision=story['revision'], decision=decision)
    else:
        if conflict and not byob.same_requirements(link, item):
            story = ledger._by_id(document, 'stories', link['storyId'])
            require(unstarted(document, story),
                    'Reconcile active or frozen work with an owner decision before continuing.')
        sid = byob.merge(document, dict(item=item, mapping=req.get('requirements')))
    if conflict:
        # A human can restore the original requirements at a later revision.
        # In that case merge leaves the Story and its old snapshot untouched.
        link.update(byob.pick(item, byob.snapshot_keys(item)))
        del conflicts[sid]
    return dict(storyId=sid, item=item, story=ledger._by_id(document, 'stories', sid))


def evaluate(document, req):
    """Plan a change on a copy or perform that identical change under the ledger lock."""
    op = req['op']
    require(op in ARGS, 'Unknown connected operation.')
    fields(req, COMMON, ARGS[op])
    key = scope(req)
    observed = capabilities(req['capabilities'])
    config = next((c for c in document.get('backlogConnections', []) if scope(c) == key), None)
    if op == 'discover':
        return calibration(document, req, config)
    require(config, 'Discover this connection and source first.')
    allowed = observed.intersection(config['capabilities'])
    if op == 'status':
        return dict(configuration=byob.pick(config, CONFIG), available=sorted(allowed),
                    pending=list(config['pending'].values()), reconciliation=config.get('reconciliation', {}))
    if op == 'cancel':
        return cancel(document, config, req)
    if op == 'list':
        require('list' in allowed and isinstance(req['rows'], list), 'Listing unavailable.')
        items = [item_from(row, config) for row in req['rows']]
        for field in ('uid', 'key'):
            ledger.unique([item[field] for item in items], 'item '+field)
        return dict(items=items)
    item = None if op == 'create' else item_from(req['row'], config)
    if op == 'read':
        return dict(item=item)
    if op == 'verify':
        return verified(document, req, config, item)
    if op == 'pull':
        require(not any(p['action'].get('uid') == item['uid'] or
                        (p['action']['op'] == 'create' and p['action']['marker'] in item['body'])
                        for p in config['pending'].values()), 'Verify the pending operation first.')
        return pull(document, config, req, item)
    sid = req['storyId']
    story = ledger._by_id(document, 'stories', sid)
    for other in document.get('backlogConnections', []):
        require(sid not in other.get('reconciliation', {}), 'Reconcile changed requirements before publishing.')
        for pending in other['pending'].values():
            if pending['storyId'] == sid:
                return dict(storyId=sid, pending=True, operationId=pending['operationId'], action=None)
    from aim_quality.progress import activity_report
    activity = activity_report(document, None)['stories'].get(sid)
    column = ledger.story_work.column(dict(story, activity=activity or {}))
    action = plan_action(document, req, config, allowed, story, item, column)
    result = dict(storyId=sid, column=column, action=action)
    if not action:
        if op == 'transition' and config['statusMapping'].get(column) != item['state']:
            result.update(unavailable=op)
        return result
    if action['op'] not in allowed:
        return dict(result, action=None, unavailable=action['op'])
    if action['op'] == 'comment' and any(r['marker'] == action['marker'] for r in config['receipts'].values()):
        return dict(result, action=None, alreadyVerified=True)
    # The locked commit advances this revision. Preview and apply agree,
    # but even an identical retry after cancellation is a different attempt.
    entry = dict(storyId=sid, storyRevision=story['revision'], action=action, attempt=document['revision'],
                 requirements=req.get('requirements'))
    op_id = operation_id(entry)
    intent = intent_id(entry)
    require(not any(receipt.get('intent', key) == intent for key, receipt in config['receipts'].items()),
            'Stale observation. Read the item again.')
    config['pending'][op_id] = dict(entry, operationId=op_id)
    return dict(result, operationId=op_id)


def connected(repo, request):
    """One stdin envelope. Only a confirmed operation ID can acknowledge a remote effect."""
    repo = Path(repo).resolve()
    require(repo.is_dir() and isinstance(request, dict), 'Expected a repository and JSON request.')
    req = dict(request)
    apply = req.pop('apply', None)
    document, token = ledger.load(repo)
    candidate = copy.deepcopy(document)
    result = evaluate(candidate, req)
    changed = candidate != document
    if changed:
        ledger.validate_document(candidate)
    result.update(dispatch=False, changed=changed)
    op = req['op']
    if op in ('list', 'read', 'status') or result.get('ready') is False:
        require(apply is None, 'Read-only or incomplete configuration.')
        return result
    if op == 'verify':
        require(apply is None, 'Verification uses the pending operation ID.')
    else:
        preview = digest([token, req, result])
        result.update(previewSha256=preview)
        if apply is None:
            return result
        require(apply == preview, 'Stale preview. Refresh the selection.')
    if changed:
        ledger.execute(repo, 'byob-connected', req, token)
    result.update(applied=changed, dispatch=bool(changed and result.get('action')))
    return result
