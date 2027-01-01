#!/usr/bin/env python3
# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_byob.py
"""Bring Your Own Backlog. Preview one source-bound Story transaction at a time."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import re
import sys

import aim_byob_remote as remote
import aim_stories as ledger
from aim_stories import digest, fields, require, text
from aim_quality.profiles import read_repo_profile
from aim_runtime_lock import runtime_lock


SNAPSHOT = ('provider', 'source', 'key', 'uid', 'title', 'body', 'revision', 'state', 'url')
MAPPING = ('persona', 'need', 'benefit', 'priority', 'acceptanceCriteria')


def pick(data, names):
    return {name: data[name] for name in names}


def snapshot_keys(item):
    return SNAPSHOT + (('connection', 'origin') if item.get('provider') == 'connected' else ())


def namespace(item):
    if item['provider'] == 'connected':
        return ('connected', item['connection'], item['source'])
    return (item['provider'],)


def canonical(data):
    if data.get('provider') == 'connected':
        from aim_byob_connected import validate_item
        validate_item(data)
        return data
    return normalize(data)


def normalize(data):
    """Accept an adapter snapshot or the native connected-app read result."""
    require(isinstance(data, dict), 'Expected a backlog item.')
    if 'card' in data:
        board, card = data['board'], data['card']
        require(board['id'] == card['boardId'] and not board.get('closed') and card['closed'] is False,
                'Wrong board or archived Trello card.')
        key = card['id'].split('/')[-1]
        data = dict(provider='trello', source=board['shortLink'], key=key, uid=key,
                    title=card['name'], body=card['description'] or '', revision=card['lastActivityAt'],
                    state=card['listId'].split('/')[-1], url=card['shortUrl'],
                    lists={row['objectId']: row['name'] for row in board['lists']})
        require(data['state'] in data['lists'], 'Supply all open lists from this board.')
    elif 'issue' in data:
        row = data['issue']
        require('pull_request' not in row, 'Choose an issue, not a pull request.')
        url = row.get('html_url') or row['url']
        data = dict(provider='github', source='/'.join(url.split('/')[3:5]),
                    key=str(row.get('issue_number') or row.get('number')), uid=str(row['id']),
                    title=row['title'], body=row['body'] or '', revision=row['updated_at'],
                    state=row['state'], url=url)
    fields(data, SNAPSHOT, ('lists', 'labels'))
    data = dict(data)
    for k in SNAPSHOT:
        if k != 'body':
            text(data[k], k)
    require(isinstance(data['body'], str), 'Expected a description.')
    provider, key = data['provider'], data['key']
    remote._target(provider, data['source'], key)
    if provider == 'github':
        data['source'] = data['source'].lower()
        require(data['url'].lower() == f"https://github.com/{data['source']}/issues/{key}"
                and data['state'] in ('open', 'closed') and re.fullmatch('[1-9][0-9]*', data['uid']),
                'Invalid GitHub issue.')
    else:
        require(data['uid'] == key and re.fullmatch('[0-9a-f]{24}', data['state'])
                and re.fullmatch(r'https://trello\.com/c/[a-zA-Z0-9]{8}(?:/[^?#\s]*)?', data['url']),
                'Invalid Trello card.')
        data['url'] = '/'.join(data['url'].split('/')[:5])
    return data


def validate_links(links, stories):
    for link in links:
        keys = snapshot_keys(link)
        fields(link, keys + ('storyId', 'storyRevision'))
        canonical(pick(link, keys))
        require(link['storyId'] in stories and type(link['storyRevision']) is int
                and 0 < link['storyRevision'] <= stories[link['storyId']]['revision'],
                'Invalid linked Story revision.')
    ledger.unique([row['storyId'] for row in links], 'linked Story')
    for keys in [('uid',), ('source', 'key')]:
        ledger.unique([namespace(row) + tuple(row[k] for k in keys) for row in links], 'backlog link')


def find_link(document, item):
    for link in document.get('backlogLinks', []):
        if namespace(link) != namespace(item):
            if (link['provider'] == 'connected') != (item['provider'] == 'connected'):
                require(not item['url'] or item['url'] != link['url'],
                        'Already linked through another BYOB interface. Use the existing link.')
            continue
        same = (link['source'], link['key']) == (item['source'], item['key'])
        if same or link['uid'] == item['uid']:
            require(same and link['uid'] == item['uid'], 'Backlog item moved or replaced. Reconcile its identity.')
            return link


def draft(item):
    checks = re.findall(r'^[ \t]*[-*] \[[ xX]\][ \t]+([^\n]+)', item['body'], re.M)
    return dict(status='draft', persona='To refine', need=item['title'], benefit='To refine',
                priority=100, acceptanceCriteria=[
                    dict(id='AC-' + digest(line)[:16].upper(), text=line)
                    for line in dict.fromkeys(checks or ['Define observable acceptance criteria.'])])


def publication(story, provider, source, *, separate=False):
    gap = '\n\n' if separate else '\n'
    criteria = gap.join(f"- [ ] {ac['id']}: {ac['text']}" for ac in story['acceptanceCriteria'])
    marker = digest([provider, source, story['id']])
    return (f"As {story['persona']}, I want {story['need']} so that {story['benefit']}.\n\n"
            f"Acceptance criteria{gap}{criteria}\n\n[AIM:{marker}]")


def same_body(actual, expected):
    return actual.replace('\r\n', '\n').rstrip() == expected.replace('\r\n', '\n').rstrip()


def same_requirements(link, item):
    return link['title'] == item['title'] and same_body(link['body'], item['body'])


def merge(document, request):
    """Used both on a preview copy and inside the locked Story transaction."""
    item = canonical(request['item'])
    provider = item.get('connection', item['provider'])
    scope = namespace(item) if item['provider'] == 'connected' else provider
    link = find_link(document, item)
    mapping, existing = request.get('mapping'), request.get('bind')
    sid = link['storyId'] if link else existing or 'US-BYOB-' + digest([scope, item['uid']])[:20].upper()
    current = next((s for s in document['stories'] if s['id'] == sid), None)
    if mapping is not None:
        fields(mapping, MAPPING, ('epicId',))
    if existing:
        require(sid == existing and current and not mapping
                and item['title'] == current['title']
                and any(same_body(item['body'], publication(current, scope, item['source'], separate=style))
                        for style in ((False, True) if item['provider'] == 'connected' else (False,))),
                'Published Story does not match the remote item.')
    elif link and same_requirements(link, item) and (mapping is None or (
            current['revision'] == link['storyRevision'] and current['status'] != 'draft'
            and all(current[k] == v for k, v in mapping.items()))):
        require(current['revision'] == link['storyRevision'],
                'Local requirements changed. Reconcile with an explicit mapping.')
        return sid
    else:
        require(link or not current, 'Story ID already exists.')
        if current:
            require(not current.get('work') and current['status'] in ('draft', 'ready'),
                    'Cannot replace active or completed work.')
            require(mapping or (current['revision'] == link['storyRevision'] and current['status'] == 'draft'),
                    'Reconcile local and remote requirements with an explicit mapping.')
        if mapping is not None:
            content = dict(mapping, status='ready')
        else:
            content = draft(item)
        group = 'BYOB-' + digest([scope, item['source']])[:16].upper()
        epic = content.pop('epicId', current['epicId'] if current else 'EPIC-' + group)
        title = item['title'] if len(item['title']) <= 240 else item['title'][:239] + '…'
        story = dict(content, id=sid, epicId=epic, title=title)
        batch = dict(stories=[story])
        if not any(e['id'] == epic for e in document['epics']):
            require(epic == 'EPIC-' + group, 'Select an existing Epic.')
            intent = 'INT-' + group
            batch.update(intents=[dict(id=intent, statement='Deliver the selected backlog requirements.')],
                         epics=[dict(id=epic, intentId=intent, title=f"{provider} / {item['source']}"[:240],
                                     outcome='Deliver the selected Stories.',
                                     acceptanceCriteria=[dict(id='AC-STORIES', text='Selected Stories meet their criteria.')])])
        ledger._import(document, batch)
        current = next(s for s in document['stories'] if s['id'] == sid)
    record = dict(pick(item, snapshot_keys(item)), storyId=sid, storyRevision=current['revision'])
    if link:
        link.update(record)
    else:
        document.setdefault('backlogLinks', []).append(record)
    return sid


def target_list(mapping, column, lists):
    require(isinstance(mapping, dict) and set(mapping) <= dict(ledger.COLUMNS).keys(), 'Invalid status mapping.')
    if column not in mapping:
        return None
    target = text(mapping[column], 'Trello list')
    matches = [k for k, v in lists.items() if target in (k, v)]
    require(len(matches) == 1, 'Select one open Trello list by ID or unique name.')
    return matches[0]


def outbound(item, story, column, mapping, summary):
    action = pick(item, ('provider', 'source', 'key'))
    if summary is None:
        if item['provider'] == 'github':
            if item['state'] == 'closed':
                require(column == 'done', 'Issue closed outside AIM. Reconcile before publishing.')
                return None
            if column == 'done':
                return dict(action, op='close')
        else:
            state = target_list(mapping, column, item.get('lists', {}))
            if state:
                return None if state == item['state'] else dict(action, op='move', state=state)
    message = summary or f"AIM · {story['id']} · {dict(ledger.COLUMNS)[column]}"
    marker = digest([item['uid'], story['id'], story['revision'], story.get('work'), column, message])
    return dict(action, op='comment', body=f"{message}\n\n[AIM:{marker}]")


def sync(repo, op, *, provider=None, source=None, key=None, snapshot=None, mapping=None,
         status_mapping=None, story_id=None, summary=None, apply=None, connector=False):
    repo = Path(repo).resolve()
    require(repo.is_dir(), 'Missing repository.')
    status_mapping = status_mapping or {}
    if op == 'list':
        require(not apply and snapshot is None, 'List is read-only.')
        return dict(items=[normalize(item) for item in remote.list_items(provider, source)])
    require(op in ('pull', 'push', 'create'), 'Unknown operation.')
    require(mapping is None or op == 'pull' and isinstance(mapping, dict) and not story_id,
            'Mapping applies to pull only, without an existing publication ID.')
    require(summary is None or op == 'push' and text(summary, 'summary'), 'Summary applies to push only.')
    document, token = ledger.load(repo, check_evidence=op != 'pull')
    action = item = None
    changed = False
    if op == 'create':
        require(snapshot is None and not key, 'Choose a destination for create.')
        remote._target(provider, source)
        if provider == 'github':
            source = source.lower()
        sid = story_id
        story = ledger._by_id(document, 'stories', sid)
        require(not any(e['storyId'] == sid for cfg in document.get('backlogConnections', [])
                        for e in cfg['pending'].values()), 'Resolve the pending operation first.')
        require(not any(l['storyId'] == sid for l in document.get('backlogLinks', [])), 'Already linked.')
        action = dict(provider=provider, source=source, op='create', title=story['title'],
                      body=publication(story, provider, source))
        if provider == 'trello':
            target = status_mapping.get('backlog')
            require(isinstance(target, str) and re.fullmatch('[a-f0-9]{24}', target), 'Set backlog to an open list ID.')
            action['state'] = target
    else:
        if snapshot is None and story_id and op == 'push':
            link = next((l for l in document.get('backlogLinks', []) if l['storyId'] == story_id), None)
            require(link, 'Unknown linked Story.')
            require(link['provider'] != 'connected', 'Use the connected operation for this Story.')
            provider, source, key = provider or link['provider'], source or link['source'], key or link['key']
        item = normalize(snapshot if snapshot is not None else remote.get_item(provider, source, key))
        if provider == 'github' and source:
            source = source.lower()
        require(all(v is None or item[k] == v for k, v in [('provider', provider), ('source', source), ('key', key)]),
                'Unexpected provider, source or item.')
        if op == 'pull':
            request = dict(item=pick(item, SNAPSHOT), mapping=mapping, bind=story_id)
            candidate = copy.deepcopy(document)
            sid = merge(candidate, request)
            ledger.validate_document(candidate)
            changed = candidate != document
            story = ledger._by_id(candidate, 'stories', sid)
        else:
            link = find_link(document, item)
            require(link and (not story_id or link['storyId'] == story_id), 'Pull the selected item first.')
            require(same_requirements(link, item),
                    'Remote requirements changed. Reconcile before publishing.')
            sid = link['storyId']
            story = ledger._by_id(document, 'stories', sid)
            require(story['revision'] == link['storyRevision'],
                    'Local requirements changed. Reconcile before publishing.')
            board = ledger.board_summary(repo, [sid])
            require(board['storeSha256'] == token, 'Stale local Story.')
            action = outbound(item, story, board['stories'][0]['column'], status_mapping, summary)

    connector = connector or snapshot is not None
    preview = digest([op, token, connector, item, story, action, changed])
    result = dict(storyId=sid, previewSha256=preview, applied=False, action=action)
    if item:
        result.update(item=item)
    if op == 'pull':
        result.update(changed=changed, story=story)
    if apply is None:
        return result
    require(apply == preview, 'Stale preview. Recheck the Story and remote item.')
    if op == 'pull':
        if changed:
            ledger.execute(repo, 'byob-pull', request, token)
        result.update(applied=True)
    elif connector:
        result.update(dispatch=bool(action))
    elif action:
        with runtime_lock(repo / ledger.FILE, timeout=5):
            require(ledger.load(repo)[1] == token, 'Stale local Story.')
            expected = pick(item, ('uid', 'revision', 'state', 'title', 'body')) if item else None
            receipt = remote.apply_action(action, expected=expected)
        result.update(applied=True, receipt=receipt)
        if op == 'create':
            created = normalize(receipt)
            require(pick(created, ('provider', 'source')) == pick(action, ('provider', 'source')), 'Wrong destination.')
            ledger.execute(repo, 'byob-pull', dict(item=created, bind=sid), token)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('op', choices=['list', 'pull', 'push', 'create', 'connected'])
    parser.add_argument('--repo', type=Path, default=Path.cwd())
    parser.add_argument('--provider', choices=['github', 'trello'])
    parser.add_argument('--source', help='owner/repo or Trello board short link')
    parser.add_argument('--key', help='GitHub issue number or Trello card object ID')
    parser.add_argument('--story-id', help='Local Story for create, push or binding a verified creation')
    parser.add_argument('--status-mapping', type=json.loads, help='JSON map of AIM columns to Trello list names or IDs')
    parser.add_argument('--mapping', type=json.loads, help='Refined requirements as JSON for pull')
    parser.add_argument('--summary', help='Post an authorized delivery summary instead of changing status')
    parser.add_argument('--snapshot', choices=['-'], help='Read one connected-app result from stdin')
    parser.add_argument('--connector', action='store_true', help='Return a create action for a connected app')
    parser.add_argument('--apply', help='Use the matching previewSha256 to commit or dispatch this operation')
    args = parser.parse_args()
    try:
        args.repo = args.repo.resolve()
        if args.op == 'connected':
            from aim_byob_connected import connected
            require(not any(v is not None and v is not False for k, v in vars(args).items()
                            if k not in ('repo', 'op')), 'Pass connected parameters in JSON on stdin.')
            print(json.dumps(connected(args.repo, json.load(sys.stdin)), ensure_ascii=False))
            return
        profile = args.repo / 'aim.profile.yaml'
        if not (args.provider or args.source) and profile.is_file():
            data, issues = read_repo_profile(args.repo)
            require(not issues, 'Check aim.profile.yaml before using its backlog configuration.')
            config = data['aimRepoProfile'].get('backlog', {})
            args.provider, args.source = config.get('provider'), config.get('source')
            if args.status_mapping is None:
                args.status_mapping = config.get('statusMapping')
        if args.snapshot:
            args.snapshot = json.load(sys.stdin)
            require(isinstance(args.snapshot, dict), 'Expected a connected-app item.')
        require(not args.connector or args.op == 'create', 'Use --snapshot - for a connected item.')
        result = sync(**vars(args))
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"BYOB: {exc if isinstance(exc, (ValueError, OSError)) else 'Check provider data and configuration.'}\n")


if __name__ == '__main__':
    main()
