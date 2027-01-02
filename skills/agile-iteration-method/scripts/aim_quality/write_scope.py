# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/write_scope.py
"""Compare a writer's actual checkout delta to the frozen plan, without staging edits."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat

from .files import read_evidence
from .isolation import _git
from .review_proof import require


def _state(repo, name):
    path = repo / name
    try:
        info = path.lstat()
    except FileNotFoundError:
        return 'deleted'
    if stat.S_ISLNK(info.st_mode):
        return 'link:' + hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
    if not stat.S_ISREG(info.st_mode):
        return 'special:' + str(info.st_mode)
    h = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0)
    with os.fdopen(os.open(path, flags), 'rb') as stream:
        opened = os.fstat(stream.fileno())
        require(os.path.samestat(opened, info), 'File changed during scope check.')
        for chunk in iter(lambda: stream.read(262144), b''):
            h.update(chunk)
    after = path.lstat()
    require(os.path.samestat(info, after) and info.st_mtime_ns == after.st_mtime_ns
            and info.st_size == after.st_size and info.st_mode == after.st_mode,
            'File changed during scope check.')
    return f'{info.st_mode}:{h.hexdigest()}'


def _plain_files(repo):
    def fail(exc):
        raise exc
    for parent, dirs, files in os.walk(repo, onerror=fail):
        dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__')
                   and not (Path(parent) == repo and d == '.aim')]
        for name in files + [d for d in dirs if (Path(parent) / d).is_symlink()]:
            yield (Path(parent) / name).relative_to(repo).as_posix()


def snapshot(repo):
    """Clean tracked bytes are represented by HEAD. Hash dirty bytes, not just XY flags."""
    repo = Path(repo)
    if not (repo / '.git').exists():
        return dict(kind='files', files={name: _state(repo, name) for name in _plain_files(repo)})
    rows = _git(repo, '--no-optional-locks', 'status', '--porcelain=v2', '--no-renames', '-z',
                '--untracked-files=all', '--ignore-submodules=none', '--branch').split('\0')
    head, files = None, {}
    for row in rows:
        if row.startswith('# branch.oid '):
            head = row.split(' ', 2)[2]
        if not row or row.startswith('# '):
            continue
        # Porcelain v2 includes staged object IDs. Use NUL records so names
        # containing spaces, tabs or newlines remain a single path.
        prefix = {'?': 1, '1': 8, 'u': 10}.get(row[0])
        require(prefix, 'Unexpected Git status record. Inspect the checkout before handing off.')
        *status, name = row.split(' ', prefix)
        if not name.startswith('.aim/'):
            files[name] = [status, _state(repo, name)]
    require(head, 'Missing Git baseline.')
    return dict(kind='git', head=None if head == '(initial)' else head, files=files)


def changed(repo, before, after):
    require(before['kind'] == after['kind'], 'Checkout type changed. Reconcile the writer baseline.')
    old, new = before['files'], after['files']
    paths = {p for p in old.keys() | new.keys() if old.get(p) != new.get(p)}
    if before.get('head') != after.get('head'):
        base, tip = before['head'], after['head']
        args = ('diff', '--name-only', '--no-renames', '-z', base, tip) if base and tip else (
            'ls-tree', '-r', '--name-only', '-z', base or tip)
        paths.update(p for p in _git(repo, *args).split('\0') if p and not p.startswith('.aim/'))
    return paths


def capture(repo, delivery, receipt, *, preview=False):
    from aim_stories import artifact_bytes, save_artifact
    plan = delivery['executionPlan']
    task = next(t for t in plan['activities'] if t['id'] == receipt['activityId'])
    if task['kind'] == 'write' and 'orchestration' in plan:
        state = snapshot(repo)
        receipt['writeBaseline'] = (artifact_bytes(state, 'writes')[1] if preview
                                    else save_artifact(repo, state, 'writes'))


def _covered(path, claims):
    return any(path == scope or path.startswith(scope + '/') for scope in claims)


def _siblings(document, receipt):
    """Do not attribute a concurrent writer's scope to this session."""
    for d in document['deliveries']:
        tasks = {t['id']: t for t in d.get('executionPlan', {}).get('activities', [])}
        for other in d.get('activityReceipts', []):
            if other is receipt or (other['status'] != 'running' and other['updatedAt'] < receipt['at']):
                continue
            task = tasks[other['activityId']]
            if task['kind'] == 'write':
                if other['status'] == 'completed':
                    yield from (ref['path'] for ref in other['sourceBindings'])
                else:
                    yield from task['paths']


def inspect(repo, document, receipt, claims, current=None):
    from aim_stories import _ref
    if 'writeBaseline' not in receipt:
        return dict(checked=False, reason='No start baseline for this historical attempt.')
    ref = _ref(repo, receipt['writeBaseline'])
    require(ref['path'] == '.aim/writes-' + ref['sha256'] + '.json', 'Wrong write baseline.')
    before = json.loads(read_evidence(repo, ref['path']))
    paths = changed(repo, before, current or snapshot(repo))
    neighbors = list(_siblings(document, receipt))
    queued = set()
    if 'at' in receipt:
        from datetime import datetime
        from .task_queue import concurrent_outputs

        start = datetime.fromisoformat(receipt['at'].replace('Z', '+00:00')).timestamp()
        queued.update(concurrent_outputs(repo, start, paths))
    extra = [path for path in sorted(paths) if not _covered(path, claims)]
    concurrent = [p for p in extra if p in queued or _covered(p, neighbors)]
    return dict(checked=True, outside=sorted(set(extra) - set(concurrent)), concurrent=concurrent)


def check(repo, document, delivery, request):
    key = request.get('activityId')
    task = next((t for t in delivery['executionPlan']['activities'] if t['id'] == key), None)
    if not task or task['kind'] != 'write':
        return
    receipt = next((r for r in reversed(delivery.get('activityReceipts', []))
                    if r['activityId'] == key and r['status'] == 'running'), None)
    if not receipt:
        return
    report = inspect(repo, document, receipt, task['paths'])
    outside = report.get('outside', [])
    require(not outside, 'Changes outside approved write scope: ' + ', '.join(outside[:10]) +
            '. Preserve edits. Isolate unrelated work or replan the affected writer before handoff.')


def direct(repo, data):
    from aim_stories import fields, save_artifact
    from .delegation import _scope
    fields(data, ('paths',), ('baseline',))
    paths = data['paths']
    require(isinstance(paths, list) and paths, 'Name the intended write paths.')
    for path in paths:
        _scope(path)
    if 'baseline' not in data:
        (repo / '.aim').mkdir(exist_ok=True)
        ref = save_artifact(repo, snapshot(repo), 'writes')
        return dict(baseline=ref, authorityGranted=False, committed=False)
    report = inspect(repo, {'deliveries': []}, {'writeBaseline': data['baseline']}, paths)
    return dict(report, authorityGranted=False, committed=False)
