# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/behavior.py
"""Observable cases and before/after checks on actual source versions.

An observation is a host declaration, not an independent review. No command
from a project, test report or backlog is executed here.
"""
from __future__ import annotations

import itertools
import json
import math
from pathlib import Path
import subprocess

from .files import read_evidence, fingerprint, MAX_BYTES
from .review_proof import digest, fields, require


def _label(value):
    require(isinstance(value, str) and value.strip() == value and 0 < len(value) <= 512,
            'Use a nonempty, bounded behavior label without surrounding spaces.')
    return value


def _labels(items):
    require(isinstance(items, list) and items, 'Supply nonempty behavior cases.')
    keys = [' '.join(_label(value).casefold().split()) for value in items]
    require(len(set(keys)) == len(items), 'Duplicate behavior case or axis value.')
    return items


def cases(spec):
    """Use a small cross product or an explicit list of meaningful combinations."""
    if 'behaviorAxes' not in spec:
        return _labels(spec['behaviorCases']) if 'behaviorCases' in spec else []
    axes = spec['behaviorAxes']
    require('behaviorCases' not in spec and isinstance(axes, dict) and axes,
            'Choose behaviorAxes or explicit behaviorCases.')
    keys = sorted(_labels(list(axes)))
    dimensions = [_labels(axes[key]) for key in keys]
    require(math.prod(map(len, dimensions)) <= 256,
            'Select meaningful behaviorCases instead of a large cross product.')
    return _labels([' | '.join(f'{k}={v}' for k, v in zip(keys, values))
                    for values in itertools.product(*dimensions)])


def node_cases(delivery, activity):
    graph = delivery.get('executionPlan', {}).get('orchestration', {})
    return next((n.get('behaviorCases', []) for n in graph.get('nodes', [])
                 if n['id'] == activity), [])


def _rows(rows):
    require(isinstance(rows, list) and rows, 'Provide observed cases.')
    output = {}
    for row in rows:
        fields(row, ('id', 'method', 'expected', 'observed'))
        identifier = _label(row['id'])
        require(identifier not in output, 'Duplicate case observation.')
        _label(row['method'])
        for field in ('expected', 'observed'):
            value = row[field]
            require(value is not None and (not isinstance(value, str) or value.strip()),
                    'Missing expected or observed behavior.')
            json.dumps(value, allow_nan=False)
        output[identifier] = row
    return output


def _observe(repo, rows, command):
    """Only run a command supplied explicitly on this invocation, never from data."""
    require(isinstance(rows, list) and rows, 'Supply the expected cases.')
    for row in rows:
        fields(row, ('id', 'method', 'expected'))
        _label(row['id'])
    result = subprocess.run(command, cwd=repo, stdin=subprocess.DEVNULL, capture_output=True)
    require(result.returncode == 0, 'Observation command failed. A crash is not an observed regression.')
    require(len(result.stdout) <= 1_000_000, 'Return a bounded JSON observation.')
    actual = json.loads(result.stdout)
    require(isinstance(actual, dict) and set(actual) == {row['id'] for row in rows},
            'Return exactly one observed value per expected case.')
    return [dict(row, observed=actual[row['id']]) for row in rows]


def _input_digest(repo, sources, inputs):
    """Default to the other project files. Large or shared trees can name fixtures."""
    from .write_scope import _plain_files
    if inputs is None:
        product = {s['path'] for s in sources}
        paths, size = [], 0
        for name in _plain_files(repo):
            if name in product:
                continue
            path = Path(repo)/name
            length = path.lstat().st_size
            size += length
            require(len(paths) < 2048 and length <= MAX_BYTES and size <= 32_000_000
                    and not path.is_symlink() and path.is_file(),
                    'Name the stable fixtures in inputPaths for this large or nonregular checkout.')
            paths.append(name)
    else:
        paths = inputs
    return digest([fingerprint(Path(repo), p) for p in sorted(paths)])


def _inputs(repo, data, command, sources):
    paths = data.get('inputPaths')
    if paths is not None:
        require(isinstance(paths, list), 'Supply a list of inputPaths.')
        for name in paths:
            _label(name)
        paths = set(paths)
    elif not command:
        paths = set()
    # Bind the actual local adapter even when it is listed as a product source.
    adapters = set()
    for arg in command or ():
        if not arg or arg.startswith('-') or any(len(p.encode()) > 255 for p in Path(arg).parts):
            continue
        path = Path(repo) / arg
        if path.is_relative_to(repo) and '..' not in path.parts and path.is_file():
            adapters.add(path.relative_to(repo).as_posix())
    if paths is not None:
        paths = sorted(paths | adapters)
    return dict(paths=paths, fixtures=_input_digest(repo, sources, paths),
                adapter=_input_digest(repo, sources, adapters),
                conditions=digest(data.get('conditions')))


def probe(repo, data, command=None):
    """Freeze what the caller actually saw, including mismatches on the old build."""
    from aim_stories import _source_bindings, save_artifact
    fields(data, ('sourcePaths', 'cases'), ('inputPaths', 'conditions'))
    sources = _source_bindings(repo, data['sourcePaths'])
    inputs = _inputs(repo, data, command, sources)
    raw = data['cases']
    if command is not None:
        require(command, 'Supply the explicit trusted observation command.')
        raw = _observe(repo, raw, command)
        require(sources == _source_bindings(repo, data['sourcePaths']), 'Source changed during observation.')
        require(inputs == _inputs(repo, data, command, sources), 'Probe inputs changed during observation.')
    rows = _rows(raw)
    (Path(repo) / '.aim').mkdir(exist_ok=True)
    record = dict(behaviorVersion=2, sources=sources, cases=list(rows.values()), inputs=inputs)
    if command:
        record['runnerSha256'] = digest(command)
    failed = [key for key, row in rows.items() if not _passed(row)]
    return dict(evidence=save_artifact(repo, record, 'probe'), sources=sources, failed=failed,
                observation='command' if command else 'manual',
                authorityGranted=False, committed=False)


def _passed(row):
    return digest(row['expected']) == digest(row['observed'])


def _source_key(sources):
    require(isinstance(sources, list) and sources, 'Supply the reviewed source bindings.')
    for ref in sources:
        fields(ref, ('path', 'sha256'))
    return digest(sorted(sources, key=lambda ref: ref['path']))


def _records(repo, refs):
    from aim_stories import _ref
    for ref in refs:
        if not ref['path'].startswith('.aim/probe-'):
            continue
        _ref(repo, ref)
        require(ref['path'] == '.aim/probe-' + ref['sha256'] + '.json', 'Invalid probe reference.')
        data = json.loads(read_evidence(Path(repo), ref['path']))
        fields(data, ('behaviorVersion', 'sources', 'cases'), ('runnerSha256', 'inputs'))
        require(data['behaviorVersion'] in (1, 2), 'Unknown behavior evidence format.')
        inputs = data['inputs'] if data['behaviorVersion'] == 2 else None
        if inputs is not None:
            fields(inputs, ('paths','fixtures','adapter','conditions'))
            paths = inputs['paths']
            require(paths is None or (isinstance(paths, list) and all(isinstance(p,str) for p in paths)),
                    'Invalid probe input paths.')
        rows = _rows(data['cases'])
        for row in rows.values():
            row['runner'] = data.get('runnerSha256')
            row['inputs'] = inputs
        yield _source_key(data['sources']), rows


def material(report):
    return [f['id'] for f in report.get('findings', ())
            if f['status'] == 'open' and f['severity'] == 'material']


def prior_findings(repo, delivery, activity):
    """Keep open findings across stopped attempts, even after a later clean review."""
    from aim_stories import _ref
    by_hash = {digest(c): c for c in delivery.get('coreCheckpoints', [])
               if c['activityId'] == activity}
    required = {}
    for review in delivery.get('coreReviews', []):
        old = by_hash.get(review['checkpointSha256'])
        if old and not review['eligible']:
            ref = _ref(repo, review['report'])
            report = json.loads(read_evidence(repo, ref['path']))
            for key in material(report):
                required[key] = old['sourceBindings']
    return required


def integrated_findings(delivery):
    """A final review can cover multiple writers. Retest on their combined product."""
    required = {}
    for receipt in delivery.get('activityReceipts', []):
        for key in material(receipt.get('reviewAssessment', {})):
            required[key] = receipt['sourceBindings']
    return required


def require_integrated(repo, delivery):
    required = integrated_findings(delivery)
    if required:
        evidence = list(delivery['reviewEvidence'][1:])
        for receipt in delivery.get('activityReceipts', []):
            evidence.extend(receipt.get('evidence', []))
        _check(repo, [], required, delivery['productBindings'], evidence)


class CoverageGap(ValueError):
    """A failed submission keeps the same writer, attempt and allowance."""
    def __init__(self, result, target=None):
        self.details = dict(coverage=result, nextAction='return_to_writer', reviewReady=False)
        if target:
            self.details['target'] = target
        first = result['missing'][0]
        super().__init__(f"{result['passed']}/{result['total']} cases passed. "
                         f"Missing, failing or stale {first['kind']} proof for {first['id']}. "
                         "Return the open cases to the same writer before independent review.")


def _same_product(before, current):
    # A new log, added file or unrelated extra binding cannot make a new revision.
    old = {f['path']: f['sha256'] for f in before}
    new = {f['path']: f['sha256'] for f in current}
    return (old.keys() <= new.keys() and
            any(old[k] != new[k] for k in old if not k.startswith('.aim/')))


def _check(repo, wanted, regressions, current, refs, retained=(), target=None):
    cases_to_check = list(dict.fromkeys([*wanted, *regressions]))
    if not cases_to_check:
        return {}
    live = _source_key(current)
    records = list(_records(repo, refs))
    old = list(_records(repo, retained))
    missing, manual, checked = [], [], {}
    def fresh(row):
        inputs = row['inputs']
        if inputs is None:
            return False
        key = digest(inputs['paths'])
        if key not in checked:
            checked[key] = _input_digest(repo, current, inputs['paths'])
        return inputs['fixtures'] == checked[key]
    for case in cases_to_check:
        rows = [items[case] for source, items in records if source == live and case in items]
        kind = 'regression' if case in regressions else 'behavior'
        if not rows or not all(_passed(row) and fresh(row) for row in rows):
            missing.append(dict(id=case, kind=kind))
            continue
        if case in regressions:
            baseline = regressions[case]
            before = _source_key(baseline)
            failures = [items[case] for source, items in records + old
                        if source == before and case in items and not _passed(items[case])]
            rows = [green for green in rows if any(
                red['inputs'] == green['inputs'] and red['runner'] == green['runner']
                and red['method'] == green['method'] and digest(red['expected']) == digest(green['expected'])
                for red in failures)]
            if not rows or not _same_product(baseline, current):
                missing.append(dict(id=case, kind=kind))
                continue
        if not any(row['runner'] for row in rows):
            manual.append(case)
    result = dict(total=len(cases_to_check), passed=len(cases_to_check)-len(missing),
                  missing=missing, manualCases=manual)
    if missing:
        raise CoverageGap(result, target)
    return result


def _target(delivery, activity):
    receipt = next((r for r in reversed(delivery.get('activityReceipts', []))
                    if r['activityId'] == activity), {})
    return dict(deliveryId=delivery['id'], activityId=activity,
                session=receipt.get('session'), attempt=receipt.get('attempt'))


def require_review_inputs(repo, delivery, review, finishing=None):
    """On rework check the combined result before spending another review start."""
    required = {}
    for receipt in delivery.get('activityReceipts', []):
        if receipt['activityId'] == review['id']:
            for case in material(receipt.get('reviewAssessment', {})):
                required[case] = receipt['sourceBindings']
    if not required:
        return
    from aim_stories import _source_bindings
    receipts = {r['activityId']:r for r in delivery['activityReceipts']}
    deps = [receipts.get(k, {}) for k in review['dependsOn']]
    if finishing and any(r.get('status') != 'completed' or
                         r.get('reworkRevision', 0) != delivery.get('activityReworkRevision', 0) for r in deps):
        return
    evidence = [ref for r in receipts.values() if r['status']=='completed'
                and r.get('reworkRevision',0)==delivery.get('activityReworkRevision',0)
                for ref in r['evidence']]
    # Each finding belongs to the snapshot its reviewer actually inspected.
    groups = {}
    for case, baseline in required.items():
        paths = tuple(sorted(s['path'] for s in baseline))
        groups.setdefault(paths, {})[case] = baseline
    for paths, findings in groups.items():
        current = _source_bindings(repo, list(paths))
        _check(repo, [], findings, current, evidence,
               target=_target(delivery, finishing) if finishing else None)


def require_writer(repo, delivery, activity, sources, evidence, *, completion=False):
    wanted = node_cases(delivery, activity)
    required = prior_findings(repo, delivery, activity)
    checkpoints = [c for c in delivery.get('coreCheckpoints', []) if c['activityId'] == activity]
    retained = [ref for c in checkpoints for ref in c['evidence']]
    # The last checked core is reusable only while the handoff bytes still match.
    if completion and checkpoints and _source_key(checkpoints[-1]['sourceBindings']) == _source_key(sources):
        evidence = evidence + checkpoints[-1]['evidence']
    return _check(repo, wanted, required, sources, evidence, retained, _target(delivery, activity))


def _assignment(repo, data, wanted):
    """A subset of a running writer's frozen cases is never the whole assignment."""
    from aim_stories import FILE, load
    explicit = 'deliveryId' in data or 'activityId' in data
    if not explicit and (not wanted or not (Path(repo)/FILE).exists()):
        return None
    document, _ = load(repo, check_evidence=False)
    matches = []
    for delivery in document['deliveries']:
        for receipt in delivery.get('activityReceipts', []):
            if receipt['status'] != 'running':
                continue
            key = receipt['activityId']
            frozen = node_cases(delivery, key)
            if explicit:
                if (data.get('deliveryId'), data.get('activityId')) != (delivery['id'],key):
                    continue
            elif not set(wanted).intersection(frozen):
                continue
            matches.append((delivery, key, frozen))
    require(len(matches) == 1 or (not explicit and not matches),
            'Select one running writer by deliveryId and activityId.')
    return matches[0] if matches else None


def coverage(repo, data):
    """Check a Direct change or a frozen Native assignment without mutating either."""
    from aim_stories import _source_bindings, _refs
    fields(data, (), ('behaviorAxes', 'behaviorCases', 'sourcePaths', 'evidence', 'regressions', 'deliveryId', 'activityId', 'model', 'reasoningEffort', 'together'))
    wanted = cases(data)
    required = data.get('regressions', {})
    require(isinstance(required, dict), 'Invalid regression baselines.')
    assignment = _assignment(repo, data, wanted)
    target = None
    if assignment:
        delivery, activity, frozen = assignment
        target = _target(delivery, activity)
        wanted = list(dict.fromkeys(frozen + wanted))
        required = {**required, **prior_findings(repo, delivery, activity)}
    require(wanted or required, 'Name cases or regression baselines.')
    result = dict(behaviorCases=wanted, authorityGranted=False, committed=False, verified=False)
    if assignment:
        from .sizing import assignment_packages
        receipt = next(r for r in reversed(delivery['activityReceipts']) if r['activityId']==activity)
        packages = assignment_packages(delivery, receipt)
        if 'modelSelection' not in receipt and data.get('model'):
            from .sizing import work_packages
            nodes = delivery['executionPlan'].get('orchestration', {}).get('nodes', [])
            node = next((n for n in nodes if n['id']==activity), {})
            packages = work_packages(node, dict(model=data['model'],reasoningEffort=data.get('reasoningEffort')))
    else:
        from .sizing import work_packages
        packages = work_packages(dict(behaviorCases=wanted,together=data.get('together',[])),
                                 dict(model=data.get('model'),reasoningEffort=data.get('reasoningEffort')))
    if packages:
        result['workPackages'] = packages
    if 'evidence' in data or 'sourcePaths' in data:
        refs = _refs(repo, data.get('evidence'))
        report = _check(repo, wanted, required, _source_bindings(repo, data.get('sourcePaths')), refs, target=target)
        result.update(report, verified=not report['manualCases'])
    return result
