# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/workspaces.py
"""Bind disposable source checkouts to existing Story attempts in the target ledger."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
import tempfile
from pathlib import Path

from aim_runtime_lock import runtime_lock
from . import isolation as git
from .core_review import checkpoints, stage, writer
from .deferral import execution_active
from .graph import project_graph
from .orchestration_runtime import _activation
from .review_proof import digest, require, start_digest


def authoritative(repo):
    """Do not let a source-only worker create an independent backlog."""
    repo = Path(repo).resolve()
    if 'aim-workers' in repo.parts and any(
            p.parent.name == 'aim-workers' and (p / 'worker.json').is_file() for p in repo.parents):
        raise ValueError('Source-only worktree. Run AIM in the authoritative target checkout.')
    link = repo / '.git'
    if link.is_file():
        with link.open() as f:
            pointer = f.readline(4096).strip()
        if pointer.startswith('gitdir: ') and (repo / pointer[8:] / 'aim-worker').is_file():
            raise ValueError('Use the authoritative target checkout for AIM operations.')


def _identity(delivery, receipt):
    return dict(deliveryId=delivery['id'], activityId=receipt['activityId'],
                attempt=receipt['attempt'], session=receipt['session'],
                startSha256=start_digest(receipt), scopeSha256=delivery['scopeSha256'],
                stage=stage(delivery, receipt), checkpointCount=len(checkpoints(delivery, receipt)))


def _current(repo, request, expected=None):
    from aim_stories import load
    document, token = load(repo, live_id=request['deliveryId'])
    require(expected is None or expected == token, 'Stale backlog digest. Recover this same attempt.')
    delivery = next((d for d in document['deliveries'] if d['id'] == request['deliveryId']), None)
    require(delivery and delivery['status']=='in_progress' and execution_active(document, delivery)
            and delivery['approval']['scopeSha256']==delivery['scopeSha256'], 'Expected approved work in progress.')
    activation = _activation(delivery, request['coordinatorSession'])
    require(activation['coordinatorSession'] == request['coordinatorSession'], 'Only the active coordinator integrates.')
    task, receipt = writer(delivery, request['activityId'], request['attempt'])
    require(receipt['session'] == request['session'], 'Wrong writer session.')
    if 'modelSelection' in receipt:
        from .model_pool import observation_mismatch
        observations = receipt.get('modelObservationHistory', [])
        if 'modelObservation' in receipt:
            observations = observations + [receipt['modelObservation']]
        require(not any(observation_mismatch(receipt['modelSelection'], item) for item in observations),
                'Cannot integrate a rejected launch or known model mismatch.')
    graph = project_graph(repo, document, token, delivery['id'])
    require(any(a['id']==task['id'] and a['status']=='running' for a in graph['activities']),
            'Writer is no longer running with fresh inputs.')
    binding = _identity(delivery, receipt)
    require(binding['stage'] in ('usable_core','correct_core','expansion','assigned_work'),
            'Complete independent core review and checked expansion first.')
    return binding, task['paths']


def _evidence(repo, key, record):
    path = repo / '.aim' / ('integration-' + key + '.json')
    body = {k:record[k] for k in ('binding','branch','base','target','tip','commit','files','checkSha256')}
    payload = (json.dumps(body, sort_keys=True) + '\n').encode()
    require(not path.is_symlink(), 'Invalid integration evidence path.')
    if not path.exists():
        # A process interruption must not publish an empty or partial proof.
        with tempfile.NamedTemporaryFile(dir=path.parent) as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
            try:
                os.link(f.name, path)
            except FileExistsError:
                pass
    require(not path.is_symlink() and path.read_bytes() == payload, 'Integration evidence changed.')
    return dict(path=path.relative_to(repo).as_posix(), sha256=hashlib.sha256(payload).hexdigest())


def bind_integration(repo, delivery, request):
    """Bind the integrated revision automatically at checkpoint/completion, including continue."""
    if not (repo / '.git/aim-workers').exists() and not (repo / '.git').is_file():
        return request
    activity = request.get('activityId')
    receipt = next((r for r in reversed(delivery.get('activityReceipts', []))
                    if r['activityId'] == activity and r['status']=='running'), None)
    if not receipt:
        return request
    binding = _identity(delivery, receipt)
    key = digest(binding)
    folder = git._folder(repo, key)
    if not (folder / 'worker.json').is_file():
        return request
    record = git._read(folder)
    require(record.get('commit') and record['binding']==binding, 'Finish checked integration before binding this work.')
    git.verify_result(repo, record)
    ref = _evidence(repo, key, record)
    evidence = request.get('evidence')
    require(isinstance(evidence, list) and evidence, 'Supply actual product evidence.')
    require(all(p in request.get('sourcePaths', []) for p in record['files']),
            'Include the integrated product files in the current source bindings.')
    return dict(request, evidence=evidence if ref in evidence else evidence + [ref])


def operate(repo, operation, request, expected, check, *, stopped_probe=None):
    from aim_stories import FILE
    repo = Path(repo).resolve()
    authoritative(repo)
    if operation == 'workspaces':
        rows = []
        for path in sorted(git._store(repo).glob('*/worker.json')):
            folder = git._folder(repo, path.parent.name)
            record = git._read(folder)
            if (folder/'work').exists() or (folder/'probe').exists() or not record.get('commit'):
                rows.append(dict(key=folder.name, **record))
        return dict(workspaces=rows)
    if operation == 'cleanup':
        return git.cleanup(repo, request['key'])
    require(expected and set(request)=={'deliveryId','activityId','attempt','session','coordinatorSession'},
            'Supply the current store digest and exact running writer and coordinator identities.')
    binding, paths = _current(repo, request, expected)
    key = digest(binding)

    @contextmanager
    def guard():
        # Never hold the product lock over a checkout, test command or host wait.
        with runtime_lock(repo / FILE, timeout=5):
            require(_current(repo, request) == (binding, paths), 'Writer changed during integration.')
            yield

    if operation == 'prepare':
        result = git.prepare(repo, key, paths, binding=binding)
        with guard():
            return dict(key=key, **result)
    require(operation=='integrate', 'Unknown workspace action.')
    saved = git._read(git._folder(repo, key))
    require(saved['binding']==binding and saved['paths']==paths, 'Workspace assignment changed.')
    # The current ledger binds existing files. Reject deletions, oversize files
    # or unsafe source paths while all work is still on the detached checkout.
    from aim_stories import _source_bindings
    result = git.integrate(repo, key, check, guard=guard, validate_sources=_source_bindings,
                           stopped_probe=stopped_probe)
    evidence = _evidence(repo, key, result)
    try:
        git.cleanup(repo, key)
        cleanup = 'removed'
    except (OSError, ValueError) as exc:
        cleanup = 'preserved: ' + str(exc)
    return dict(key=key, **result, evidence=evidence, cleanup=cleanup)
