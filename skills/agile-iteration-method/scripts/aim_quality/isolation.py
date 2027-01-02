# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/isolation.py
"""Optional detached Git workers. Only a checked fast-forward can change the target.

No host sessions, shell commands from stored data, branch creation, resets or
forced removals. The coordinator supplies a trusted integrated check explicitly.
"""
from __future__ import annotations

from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

from aim_runtime_lock import runtime_lock
from .delegation import _scope
from .execution import run_check, StopUnconfirmed


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_TERMINAL_PROMPT='0', GIT_NO_REPLACE_OBJECTS='1', GIT_OPTIONAL_LOCKS='0')
    command = ['git', '-c', 'core.hooksPath=' + os.devnull, '-c', 'submodule.recurse=false',
               '-c', 'core.fsmonitor=false', '-C', str(root), *args]
    result = subprocess.run(command, capture_output=True, env=env, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise ValueError('Git ' + args[0] + ' failed. Preserve the checkout and reconcile.')
    return result.stdout.decode().rstrip('\n')


def _head(root):
    return _git(root, 'rev-parse', '--verify', 'HEAD')


def _clean(root, *, removing=False):
    flags = _git(root, 'ls-files', '-v', '-z').split('\0')
    _need(all(not f or f.startswith('H ') for f in flags), 'Hidden or conflicted Git entries. Preserve checkout.')
    args = ['status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignore-submodules=none']
    if removing:
        args.append('--ignored')
    _need(not _git(root, *args), f'Preserve uncommitted or untracked files in {root}.')


def _store(repo):
    _need(Path(_git(repo, 'rev-parse', '--show-toplevel')).resolve() == repo, 'Use the Git project root.')
    base = Path(_git(repo, 'rev-parse', '--absolute-git-dir'))
    directory = base / 'aim-workers'
    _need(not directory.is_symlink(), 'Invalid workspace store.')
    return directory


def _folder(repo, key):
    _need(isinstance(key, str) and re.fullmatch('[A-Za-z0-9_-]{1,96}', key), 'Invalid worker key.')
    folder = _store(repo) / key
    _need(not folder.is_symlink(), 'Invalid worker directory.')
    return folder


def _save(path, record):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as f:
        json.dump(record, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def _read(folder):
    record = json.loads((folder / 'worker.json').read_bytes())
    _need(record['path'] == str(folder / 'work') and not (folder / 'work').is_symlink(),
          'Worker location changed.')
    return record


def _target(repo, record):
    _need(_git(repo, 'symbolic-ref', 'HEAD') == record['branch'], 'Target branch changed.')
    admin = _store(repo).parent
    _need(not any((admin / p).exists() for p in
                  ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply', 'sequencer')),
          'Finish existing Git operation first.')
    _clean(repo)
    _git(repo, 'merge-base', '--is-ancestor', record['base'], 'HEAD')
    return _head(repo)


def _detached(repo, path, *, creating=False):
    _need(path.is_dir() and not path.is_symlink() and (path / '.git').is_file()
          and Path(_git(path, 'rev-parse', '--show-toplevel')).resolve() == path
          and _git(path, 'rev-parse', '--abbrev-ref', 'HEAD') == 'HEAD'
          and _git(repo, 'rev-parse', '--path-format=absolute', '--git-common-dir') ==
              _git(path, 'rev-parse', '--path-format=absolute', '--git-common-dir'),
          'Expected the original detached worker in this repository.')
    marker = Path(_git(path, 'rev-parse', '--absolute-git-dir')) / 'aim-worker'
    if creating:
        with marker.open('x') as stream:
            stream.write(str(path))
    _need(marker.is_file() and not marker.is_symlink() and marker.read_text() == str(path),
          'Worker ownership marker missing or changed.')
    return _head(path)


def _add(repo, path, commit):
    _git(repo, 'worktree', 'add', '--detach', str(path), commit)
    _need(_detached(repo, path, creating=True) == commit, 'Unexpected worktree base.')


def check_target(repo):
    """Check the existing target without creating a worker or touching the index."""
    try:
        _target(repo, dict(base=_head(repo), branch=_git(repo, 'symbolic-ref', 'HEAD')))
        _git(repo, 'check-ignore', '-q', '.aim/product-backlog.json')
        _git(repo, 'var', 'GIT_AUTHOR_IDENT')
        _git(repo, 'var', 'GIT_COMMITTER_IDENT')
    except (OSError, ValueError) as exc:
        raise ValueError('Isolated Git target unavailable. Preserve it and recheck safe sequential work. ' + str(exc)) from exc


def prepare(repo, key, paths, *, binding=None):
    repo = Path(repo).resolve()
    folder = _folder(repo, key)
    folder.mkdir(parents=True, exist_ok=True)
    _need(isinstance(paths, list) and paths and all(
        not {'.git', '.aim'}.intersection(_scope(p).casefold().split('/')) for p in paths),
        'Use explicit product scopes outside .git and .aim.')
    with runtime_lock(folder / 'worker.json', timeout=5):
        path = folder / 'work'
        file = folder / 'worker.json'
        if file.exists():
            record = _read(folder)
            _need('pendingProbe' not in record, 'Confirm the pending check with the host first.')
            _need(record['paths'] == paths and record.get('binding') == binding, 'Attempt or paths changed.')
            _target(repo, record)
            if path.exists():
                _detached(repo, path)
                return record
            _need(not record.get('started'), 'Worker missing or already cleaned. Inspect its receipt.')
        else:
            record = dict(path=str(path), base=_head(repo), branch=_git(repo, 'symbolic-ref', 'HEAD'),
                          paths=paths, binding=binding)
            _target(repo, record)
            _save(file, record)
        try:
            _add(repo, path, record['base'])
        except (ValueError, OSError):
            # An unavailable checkout must not impose an integration gate
            # on shared work. Keep any materialized checkout for inspection.
            if not path.exists() and not path.is_symlink():
                file.unlink(missing_ok=True)
            raise
        record['started'] = True
        _save(file, record)
        return record


def _diff(repo, base, head):
    return [p for p in _git(repo, 'diff', '--no-renames', '--name-only', '-z', base, head).split('\0') if p]


def _remove(repo, path, commit):
    if path.exists():
        _need(_detached(repo, path) == commit, 'Unmerged work retained.')
        _clean(path, removing=True)
        _git(repo, 'worktree', 'remove', str(path))


def _probe(repo, folder, record, check):
    candidate = record['probeCommit']
    path = folder / 'probe'
    _add(repo, path, candidate)
    # Write before launch. Even a hard interruption must leave a visible hold.
    record['pendingProbe'] = secrets.token_hex(16)
    _save(folder / 'worker.json', record)
    try:
        run_check(path, check)
    except StopUnconfirmed:
        raise
    except ValueError:
        # A known failure with confirmed termination may clean a pristine probe.
        _finish_probe(repo, folder, record)
        raise
    _need(path.is_dir(), 'Checked probe disappeared. Preserve the worker and inspect the host.')
    _finish_probe(repo, folder, record)


def _finish_probe(repo, folder, record):
    _remove(repo, folder / 'probe', record['probeCommit'])
    del record['pendingProbe']
    _save(folder / 'worker.json', record)


def integrate(repo, key, check, *, guard=nullcontext, validate_sources=None, stopped_probe=None):
    repo = Path(repo).resolve()
    folder = _folder(repo, key)
    _need(isinstance(check, list) and check and all(isinstance(x, str) for x in check),
          'Supply an explicit trusted integrated check.')
    with runtime_lock(folder / 'worker.json', timeout=5):
        record = _read(folder)
        path = Path(record['path'])
        target = _target(repo, record)
        file = folder / 'worker.json'
        check_id = hashlib.sha256(json.dumps(check).encode()).hexdigest()
        if 'pendingProbe' in record or stopped_probe is not None:
            _need(stopped_probe and stopped_probe == record.get('pendingProbe'),
                  'Inspect the host and confirm termination of this exact pending probe first.')
            with guard():
                _finish_probe(repo, folder, record)
        if 'candidate' in record:
            _remove(repo, folder / 'probe', record.get('probeCommit',record['candidate']))
            if _git(repo, 'merge-base', target, record['candidate']) == record['candidate']:
                _need(record.get('tested'), 'Unverified candidate already present. Inspect manually.')
                _need(check_id == record['checkSha256'], 'Replay must name the tested check.')
                verify_result(repo, record)
                if target != record['candidate']:
                    record['probeCommit'] = target
                    _save(file, record)
                    _probe(repo, folder, record, check)
                with guard(), runtime_lock(folder.parent / "target", timeout=5):
                    _need(_target(repo, record) == target, 'Target advanced during replay.')
                    verify_result(repo, record)
                    record.update(commit=record['candidate'])
                    _save(file, record)
                    return dict(record, verifiedHead=target)
            _need('commit' not in record, 'Previously integrated history changed.')
        tip = _detached(repo, path)
        _clean(path)
        base = record['base']
        _git(repo, 'merge-base', '--is-ancestor', base, tip)
        _need(not _git(repo, 'rev-list', '--merges', base + '..' + tip), 'Worker must have linear history.')
        files = _diff(repo, base, tip)
        _need(files, 'No committed worker changes.')
        scopes = record['paths']
        history = _git(repo, 'log', '--format=', '--no-renames', '--name-only', '-z', base+'..'+tip)
        changed = {p for p in history.split('\0') if p}
        _need(changed == set(files), 'Commit history contains changes beyond the final scope.')
        _need(all(any(p == s or p.startswith(s + '/') for s in scopes) for p in files),
              'Worker changes exceed the approved scope.')
        _need(not set(files).intersection(_diff(repo, base, target)), 'Target changed a worker file. Reconcile first.')
        if validate_sources:
            validate_sources(path, files)
        tree = _git(repo, 'merge-tree', '--write-tree', target, tip)
        _need(_diff(repo, target, tree) == files, 'Merged diff does not match the worker change.')
        _need(not _git(repo, '--literal-pathspecs', 'diff', '--name-only', '-z', tip, tree, '--', *files),
              'Merge changed worker output.')
        candidate = _git(repo, 'commit-tree', tree, '-p', target, '-p', tip, '-m', 'Integrate AIM work ' + key)
        record.update(candidate=candidate, probeCommit=candidate, tip=tip, target=target, files=files, checkSha256=check_id, tested=False)
        _save(file, record)
        _probe(repo, folder, record, check)
        with guard(), runtime_lock(folder.parent / "target", timeout=5):
            _need(_detached(repo, path) == tip, 'Worker advanced during check.')
            _clean(path)
            _verify_files(path, tip, files)
            _verify_files(repo, target, files)
            _need(_target(repo, record) == target, 'Target advanced. Recheck the new integrated result.')
            record['tested'] = True
            _save(file, record)
            _git(repo, 'merge', '--ff-only', '--no-overwrite-ignore', candidate)
            _need(_head(repo) == candidate, 'Integration did not reach the tested commit.')
            record['commit'] = candidate
            _save(file, record)
        return dict(record, verifiedHead=candidate)


def _verify_files(root, revision, paths):
    # A clean Git diff alone misses assume-unchanged, filters and files
    # reappearing after deletion. Require the actual tested bytes and mode.
    expected = {}
    for entry in _git(root, '--literal-pathspecs', 'ls-tree', '-z', revision, '--', *paths).split('\0'):
        if entry:
            meta, path = entry.split('\t', 1)
            mode, kind, oid = meta.split()
            _need(mode in ('100644', '100755') and kind == 'blob', 'Isolate only regular product files.')
            expected[path] = (mode, oid)
    for path in paths:
        item = root / path
        _need(not item.is_symlink() and item.resolve() == item, 'Integrated file path changed.')
        if path not in expected:
            _need(not item.exists(), 'Deleted or new file changed.')
            continue
        mode, oid = expected[path]
        _need(item.is_file() and bool(item.stat().st_mode & 0o100) == (mode == '100755')
              and _git(root, 'hash-object', '--no-filters', '--', path) == oid, 'Integrated files changed.')


def verify_result(repo, record):
    _need('pendingProbe' not in record, 'Confirm the pending check with the host first.')
    _need(record.get('tested') and _git(repo, 'symbolic-ref', 'HEAD') == record['branch'],
          'Integrated branch changed.')
    _git(repo, 'merge-base', '--is-ancestor', record['candidate'], 'HEAD')
    _verify_files(repo, record['candidate'], record['files'])
    path = Path(record['path'])
    if path.exists():
        _need(_detached(repo, path) == record['tip'], 'Worker advanced after integration.')
        _clean(path)


def cleanup(repo, key):
    repo = Path(repo).resolve()
    folder = _folder(repo, key)
    with runtime_lock(folder / 'worker.json', timeout=5):
        record = _read(folder)
        _need('pendingProbe' not in record, 'Confirm the pending check with the host first.')
        _need(record.get('commit') and record.get('tested') and record['candidate'] == record['commit'],
              'Unintegrated work retained.')
        _git(repo, 'merge-base', '--is-ancestor', record['tip'], record['commit'])
        _git(repo, 'merge-base', '--is-ancestor', record['commit'], record['branch'])
        _remove(repo, folder / 'work', record['tip'])
        return dict(key=key, cleaned=True)
