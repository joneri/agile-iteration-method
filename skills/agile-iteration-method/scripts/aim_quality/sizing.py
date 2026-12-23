# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/sizing.py
"""Compare matched trials and shape local steps for one writer without extra dispatch."""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
import re

from .behavior import cases
from .model_pool import _amount, _display, _need, _text, digest
from .usage import ROLES

CONTEXT = ('model', 'reasoningEffort', 'role', 'task', 'controls', 'resources',
           'unit', 'asOf', 'costBasis', 'integrationCheck')
TRIAL = {'profile', 'id', 'block', 'checkpoints', 'outcome', 'rework', 'cost'}
MIN_BLOCKS = 3


def _groups(data):
    labels = cases(data)
    _need(labels, 'Supply behaviorCases or behaviorAxes.')
    positions = {label: i for i, label in enumerate(labels)}
    together = data.get('together', [])
    _need(isinstance(together, list), 'Supply a list of coupled case groups.')
    # Remove every cut between linked cases, preserving the original action order.
    ends = list(range(len(labels)))
    for group in together:
        _need(isinstance(group, list) and len(group) >= 2 and
              all(isinstance(k, str) and k in positions for k in group) and len(set(group)) == len(group),
              'Couple at least two distinct existing behavior cases.')
        indices = [positions[k] for k in group]
        start = min(indices)
        ends[start] = max(ends[start], max(indices))
    groups = []
    start = end = 0
    for i, bound in enumerate(ends):
        end = max(end, bound)
        if i == end:
            groups.append(labels[start:i+1])
            start = i+1
    return groups


def _steps(groups, count):
    # Balance indivisible groups, not lines of code or estimated difficulty.
    return [[case for group in groups[i*len(groups)//count:(i+1)*len(groups)//count] for case in group]
            for i in range(count)]


def _value(amount):
    # usage returns decimal strings. Preserve all digits without a float round trip.
    if isinstance(amount, str):
        _need(len(amount) <= 512 and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', amount),
              'Supply a nonnegative decimal cost or null.')
        return Fraction(amount)
    return _amount(amount)


def _cost(row):
    values = row['cost']
    if values is None:
        return None
    _need(isinstance(values, dict) and set(values) == set(ROLES), 'Include all three cost roles or null.')
    amounts = {k: _value(v) for k, v in values.items() if v is not None}
    return amounts if len(amounts) == len(ROLES) else None


def _collect(rows, profile, counts):
    _need(isinstance(rows, list), 'Supply a list of trial records.')
    grouped = {count: {} for count in counts}
    seen = set()
    excluded = 0
    for row in rows:
        _need(isinstance(row, dict) and set(row) == TRIAL, 'Invalid sizing trial fields.')
        for key in ('id', 'block', 'profile'):
            _text(row[key], key)
            _need(row[key].strip() == row[key], 'Remove surrounding spaces from trial identifiers.')
        _need(re.fullmatch('[0-9a-f]{64}', row['profile']), 'Invalid trial profile digest.')
        _need(row['id'] not in seen, 'Duplicate trial id.')
        seen.add(row['id'])
        count = row['checkpoints']
        _need(type(count) is int and count > 0, 'Invalid checkpoint count.')
        _need(type(row['rework']) is int and row['rework'] >= 0, 'Count rework rounds as whole numbers.')
        _need(row['outcome'] in ('pass', 'fail', 'critical', 'interrupted', 'unobserved'),
              'Supply the independent integrated outcome or mark it unobserved.')
        amounts = _cost(row)
        if row['profile'] != profile:
            excluded += 1
            continue
        _need(count in grouped, 'Trial does not match a proposed checkpoint count.')
        _need(row['block'] not in grouped[count], 'Duplicate checkpoint variant in a trial block.')
        grouped[count][row['block']] = dict(row, amounts=amounts)
    return grouped, excluded


def _total(row):
    return sum(row['amounts'].values())


def _summary(count, steps, trials):
    outcomes = Counter(row['outcome'] for row in trials)
    unknown = sum(row['amounts'] is None for row in trials)
    signals = []
    total = per_success = None
    if trials and not unknown:
        totals = {role: sum(row['amounts'][role] for row in trials) for role in ROLES}
        if totals['coordination'] > totals['development']:
            signals.append('coordination_exceeds_development')
        amount = sum(totals.values())
        total = _display(amount)
        if outcomes['pass']:
            ratio = amount / outcomes['pass']
            per_success = str(ratio)
    return dict(checkpoints=count, steps=steps, trials=len(trials), passed=outcomes['pass'],
                failed=outcomes['fail'], critical=outcomes['critical'], interrupted=outcomes['interrupted'],
                unobserved=outcomes['unobserved'], rework=sum(row['rework'] for row in trials),
                unknownCosts=unknown, totalCost=total, costPerSuccess=per_success, signals=signals)


def _suggest(grouped, blocks):
    if len(grouped) < 2 or len(blocks) < MIN_BLOCKS:
        return None, 'insufficient_evidence'
    if any(set(rows) != blocks or any(r['outcome'] in ('interrupted', 'unobserved') for r in rows.values())
           for rows in grouped.values()):
        return None, 'incomplete_evidence'
    clean = {n: rows for n, rows in grouped.items() if all(r['outcome'] == 'pass' for r in rows.values())}
    if len(clean) == 1:
        return next(iter(clean)), 'only_consistent_pass'
    if not clean:
        return None, 'no_consistent_pass'
    if any(r['amounts'] is None for rows in clean.values() for r in rows.values()):
        return None, 'unknown_cost'
    # Only prefer lower cost when the comparison holds in every paired block.
    for n, rows in clean.items():
        if all(_total(rows[b]) < _total(other[b]) and rows[b]['rework'] <= other[b]['rework']
               for m, other in clean.items() if m != n for b in blocks):
            return n, 'lower_cost'
    return None, 'mixed_or_tied'


def sizing(data):
    _need(isinstance(data, dict) and set(CONTEXT) <= set(data) <= set(CONTEXT) | {
        'behaviorAxes', 'behaviorCases', 'together', 'checkpointCounts', 'trials'},
        'Missing or unexpected sizing fields.')
    for key in CONTEXT:
        _text(data[key], key)
    _need(data['costBasis'] in ('reported', 'estimated'), 'Separate reported and estimated costs.')
    groups = _groups(data)
    counts = data.get('checkpointCounts', [1, 2] if len(groups) > 1 else [1])
    _need(isinstance(counts, list) and counts and
          all(type(n) is int and 1 <= n <= len(groups) for n in counts)
          and len(set(counts)) == len(counts), 'Choose distinct feasible checkpoint counts.')
    layouts = {n: _steps(groups, n) for n in sorted(counts)}
    profile = digest(dict(version=1, context={k: data[k] for k in CONTEXT}, groups=groups, layouts=layouts))
    grouped, excluded = _collect(data.get('trials', []), profile, layouts)
    blocks = {block for rows in grouped.values() for block in rows}
    suggested, reason = _suggest(grouped, blocks)
    variants = [_summary(n, steps, grouped[n].values()) for n, steps in layouts.items()]
    return dict(profile=profile, variants=variants, excludedTrials=excluded, blocks=len(blocks),
                missingTrials=len(blocks)*len(layouts)-sum(v['trials'] for v in variants),
                minimumBlocks=MIN_BLOCKS, integrationCheck=data['integrationCheck'],
                unit=data['unit'], asOf=data['asOf'], costBasis=data['costBasis'], suggestedCheckpoints=suggested,
                reason=reason, sameWriter=True, independentReviewRequired=True,
                advisoryOnly=True, authorityGranted=False, committed=False)


def matched_layout(spec, labels, together):
    """Keep only a matched decision on the frozen plan, never a trial transcript."""
    result = sizing(spec)
    _need(spec['role'] == 'development' and cases(spec) == labels
          and _groups(spec) == _groups(dict(behaviorCases=labels, together=together)),
          'Match sizing to the exact ordered writer cases and coupled inputs.')
    count = result['suggestedCheckpoints']
    # A weak or incomplete trial cannot certify a layout. Avoid a tested
    # failure even if it happens to be the model's provisional default.
    failed = [v['checkpoints'] for v in result['variants'] if v['critical'] or v['failed']]
    return dict(model=spec['model'], reasoningEffort=spec['reasoningEffort'],
                profile=result['profile'], checkpoints=count, failed=failed,
                reason=result['reason'], integrationCheck=spec['integrationCheck'])


def validate_layout(node):
    groups = _groups(node)
    if 'sizing' not in node:
        return
    rule = node['sizing']
    _need(isinstance(rule, dict) and set(rule) == {'model','reasoningEffort','profile','checkpoints',
          'failed','reason','integrationCheck'}, 'Invalid checkpoint decision.')
    for key in ('model','reasoningEffort','profile','reason','integrationCheck'):
        _text(rule[key], key)
    _need(re.fullmatch('[0-9a-f]{64}',rule['profile']), 'Invalid sizing profile.')
    count = rule['checkpoints']
    _need(isinstance(rule['failed'], list) and all(type(n) is int and 1 <= n <= len(groups)
          for n in rule['failed']), 'Invalid failed checkpoint counts.')
    _need(count is None or (type(count) is int and 1 <= count <= len(groups)
          and count not in rule['failed']), 'Invalid suggested checkpoint count.')


def work_packages(node, pair):
    """Small local steps for one writer. These are never extra activity starts."""
    if not pair or not node.get('behaviorCases'):
        return None
    groups = _groups(node)
    rule = node.get('sizing')
    if rule and any(pair.get(k) != rule[k] for k in ('model','reasoningEffort')):
        rule = None
    count = rule and rule['checkpoints']
    if count is not None:
        basis = 'paired_trials'
    elif pair.get('model') == 'gpt-6-luna':
        # A starting hypothesis: focus on one independently checkable group
        # at a time. There is no review, host round trip or commit per step.
        count = len(groups)
        basis = 'provisional_model_default'
        if rule and count in rule['failed']:
            count, basis = 1, 'reassess_failed_layout'
    else:
        return None
    steps = _steps(groups, count)
    return dict(model=pair['model'], reasoningEffort=pair.get('reasoningEffort'), basis=basis,
                profile=rule['profile'] if rule else None, steps=steps, sameWriter=True,
                integrationCheck=rule['integrationCheck'] if rule else 'Exercise all cases together through the user entry point.',
                instruction='Work through these steps in order in this session. Implement, check and correct each '
                            'before moving on. Recheck affected earlier steps and the integrated result on the final '
                            'sources before independent review. Keep the same scope and budget.')


def assignment_packages(delivery, receipt):
    from .model_pool import attempt_mismatch
    if not receipt or 'modelSelection' not in receipt or attempt_mismatch(receipt):
        return None
    graph = delivery['executionPlan'].get('orchestration', {})
    node = next((n for n in graph.get('nodes', []) if n['id']==receipt['activityId']), {})
    pair = receipt['modelSelection']['requested']
    if node.get('kind') != 'write':
        return None
    if not node.get('behaviorCases') and pair['model']=='gpt-6-luna':
        # Existing criteria can guide the writer without adding new required proofs.
        task = next(t for t in delivery['executionPlan']['activities'] if t['id']==node['id'])
        labels = [s['id']+' / '+c['id'] for s in delivery['stories'] if s['id'] in task['storyIds']
                  for c in s.get('acceptanceCriteria', [])]
        if len(labels)>1:
            node = dict(node,behaviorCases=labels)
    return work_packages(node, pair)
