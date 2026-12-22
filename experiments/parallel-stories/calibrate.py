"""Time fixed reference writers. This measures the harness, not an agent or model."""
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
RULES = ('base', 'concession', 'zones')
VERIFY = [sys.executable, '-B', str(HERE / 'verify.py')]


def git(repo, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
    return subprocess.check_output(['git', *args], cwd=repo, env=env, text=True, timeout=15).strip()


def initialize(repo):
    git(repo, 'init', '-q', '-b', 'main')
    git(repo, 'config', 'user.name', 'Ticket fixture')
    git(repo, 'config', 'user.email', 'fixture@example.invalid')
    git(repo, 'config', 'commit.gpgsign', 'false')
    git(repo, 'config', 'core.hooksPath', str(repo / '.git/empty-hooks'))
    (repo / '.gitignore').write_text('.aim/\n__pycache__/\n')
    shutil.copyfile(HERE / 'TASK.md', repo / 'TASK.md')
    git(repo, 'add', '.gitignore', 'TASK.md')
    git(repo, 'commit', '-qm', 'Start from the brief alone')


def setup_worker(gate):
    global rendezvous
    rendezvous = gate


def write(repo, name):
    path = repo / (name + '.py')
    source = (HERE / 'reference' / path.name).read_bytes()
    if name == 'ticket' and any(not (repo / (rule + '.py')).exists() for rule in RULES):
        raise RuntimeError('Dependent Story started before integration')
    with path.open('xb') as stream:
        stream.write(source[:len(source)//2])
        stream.flush()
        started = time.time_ns()
        if name in RULES:
            rendezvous.wait(timeout=20)
        stream.write(source[len(source)//2:])
    ended = time.time_ns()
    subprocess.run(VERIFY + ([] if name == 'ticket' else [name]), check=True, cwd=repo, timeout=20)
    git(repo, 'add', path.name)
    git(repo, 'commit', '-qm', name)
    return dict(name=name, pid=os.getpid(), startNs=started, endNs=ended,
                candidate=git(repo, 'rev-parse', 'HEAD'))


def measure(repo, parallel):
    sys.path.insert(0, str(HERE.parents[1] / 'scripts'))
    from aim_quality.isolation import prepare, integrate, cleanup

    initialize(repo)
    width = len(RULES) if parallel else 1
    batches = [RULES] if parallel else [(story,) for story in RULES]
    context = multiprocessing.get_context('spawn')
    results, complete = [], []
    start = time.perf_counter()
    with ProcessPoolExecutor(width, mp_context=context, initializer=setup_worker,
                             initargs=(context.Barrier(width),)) as pool:
        for batch in batches + [('ticket',)]:
            base = git(repo, 'rev-parse', 'HEAD')
            checkouts = {key: prepare(repo, key, [key + '.py']) for key in batch}
            if any(item['base'] != base for item in checkouts.values()):
                raise RuntimeError('Incorrect worker baseline')
            tasks = {key: pool.submit(write, Path(item['path']), key) for key, item in checkouts.items()}
            for key, task in tasks.items():
                item = task.result(timeout=60)
                complete.append(key)
                check = VERIFY + ([] if key == 'ticket' else complete)
                merged = integrate(repo, key, check)
                if merged['commit'] != git(repo, 'rev-parse', 'HEAD'):
                    raise RuntimeError('Wrong target for integrated commit')
                cleanup(repo, key)
                results.append(dict(item, base=base, integrated=merged['commit']))

    # Read the final local branch again after all worktrees have been removed.
    subprocess.run(VERIFY, cwd=repo, check=True, timeout=20)
    elapsed = time.perf_counter() - start
    writers = results[:-1]
    overlap = min(r['endNs'] for r in writers) - max(r['startNs'] for r in writers)
    if (overlap > 0) != parallel or len({r['pid'] for r in writers}) != width:
        raise RuntimeError('Writer overlap differs from the assigned condition')
    if git(repo, 'status', '--porcelain') or git(repo, 'worktree', 'list', '--porcelain').count('worktree ') != 1:
        raise RuntimeError('Unclean integrated target or remaining worktree')
    return dict(condition='parallel' if parallel else 'serial', wallSeconds=elapsed,
                commonWriterOverlapNs=max(0, overlap), writers=results,
                integratedTree=git(repo, 'rev-parse', 'HEAD^{tree}'), journey='pass',
                rework=0, tokens=None, cost=None, independentReview=None)


if __name__ == '__main__':
    pair = []
    for parallel in (False, True):
        with tempfile.TemporaryDirectory() as folder:
            pair.append(measure(Path(folder).resolve(), parallel))
    if pair[0]['integratedTree'] != pair[1]['integratedTree']:
        raise SystemExit('Serial and parallel outputs differ')
    print(json.dumps(dict(kind='deterministic calibration', runs=pair), indent=2))
