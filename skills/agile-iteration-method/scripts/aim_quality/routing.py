# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/routing.py
"""Select a coordinator before activation or propose an approved child. Advice never launches, approves or changes the host."""
from __future__ import annotations

from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import re

from . import model_pool as pool
from .model_pool import _amount, _fields, _need, _text

# Starting hypotheses only. Versions, account support and price are separate inputs.
START = {'bounded': 'gpt-6-luna', 'visual': 'gpt-6.1-terra',
         'integration': 'gpt-6.2-sol', 'complex': 'gpt-6.3-astra'}
# Observable counterexamples survive a model change. They never train a model or authorize a launch.
PROBES = {
    'correct-breakable-surface': 'Hit only an adjacent, non-breakable surface. Confirm the target stays intact. '
                                 'Then hit the intended surface and verify that exact part changes.',
    'rest-counter': 'Replay the same protected and vulnerable approaches. Verify both damage and a real block.',
    'turn-release-continuity': 'Track every joint through turn, load and release, including between sampled windows.',
    'visible-blade-gap': 'Compare the visible weapon against the surface. Inject separate gap and intrusion faults.',
}
PAIR = ('model','reasoningEffort')
CONTEXT = ('scope','work','role')
ROLES = ('coordination', 'review', 'development')


def pair(row):
    for k in PAIR:
        _text(row[k], k, 128)
    return tuple(row[k] for k in PAIR)


def settings(row):
    _fields(row, PAIR)
    return pair(row)


def _digest(text):
    _need(isinstance(text,str) and re.fullmatch('[a-f0-9]{64}',text), 'Expected SHA-256 digest.')


def _labels(values):
    _need(isinstance(values,list), 'Expected a list of checks.')
    for v in values:
        _text(v, 'Check', 128)
    _need(len(values)==len(set(values)), 'Duplicate check.')
    return set(values)


def _metric(value):
    if isinstance(value,str):
        _need(len(value)<=128 and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',value), 'Invalid measurement.')
        return Fraction(value)
    return _amount(value)


def _blocks(task, comparisons):
    """Partial fields can reveal a missed check. Only paired blocks can pick a winner."""
    _need(isinstance(comparisons,list), 'Expected comparison blocks.')
    frozen, evidence, blocks = set(), set(), []
    for block in comparisons:
        _fields(block, CONTEXT+('date','frozen','checks','unit','trials'))
        _text(block['scope'],'Scope',256)
        _need(block['work'] in START and block['role'] in ROLES, 'Invalid comparison context.')
        _digest(block['frozen'])
        _need(block['frozen'] not in frozen, 'Do not count the same frozen control twice.')
        frozen.add(block['frozen'])
        age = (date.today()-date.fromisoformat(block['date'])).days
        _need(age>=0, 'Future comparison date.')
        _text(block['unit'],'Unit',64)
        checks = _labels(block['checks'])
        _need(checks and isinstance(block['trials'],list), 'Specify frozen checks and trials.')
        results = {}
        for row in block['trials']:
            _fields(row, PAIR+('evidence','confirmed','partial','falsePositives','cost','seconds'))
            key = pair(row)
            _digest(row['evidence'])
            _need(key not in results and row['evidence'] not in evidence, 'Duplicate trial or evidence.')
            evidence.add(row['evidence'])
            complete, partial = _labels(row['confirmed']), _labels(row['partial'])
            _need(not complete & partial and complete | partial <= checks, 'Inconsistent demonstrated checks.')
            _need(type(row['falsePositives']) is int and row['falsePositives']>=0, 'Invalid false positives.')
            _need(_metric(row['seconds'])>0, 'Invalid elapsed time.')
            cost = None if row['cost'] is None else _metric(row['cost'])
            results[key] = (checks-complete, row['falsePositives'], cost)
        _need(results, 'Supply observed results.')
        if age<=90 and all(block[k]==task[k] for k in CONTEXT):
            blocks.append(results)
    return blocks


def compare(block):
    """Summarize independently adjudicated checks, separate from the product score."""
    _fields(block, CONTEXT+('date','frozen','checks','unit','trials'))
    _blocks(block, [block])
    reviews = []
    for row in block['trials']:
        gaps = sorted(set(block['checks'])-set(row['confirmed']))
        reviews.append(dict(row, demonstrated=2*len(row['confirmed'])+len(row['partial']),
                            maximum=2*len(block['checks']), unconfirmed=gaps))
    return dict(frozen=block['frozen'],unit=block['unit'],reviews=reviews,authorityGranted=False)


def _comparisons(data):
    # Only load the shipped redacted observations or explicitly supplied host data.
    if 'comparisons' in data:
        return data['comparisons']
    defaults = json.loads(Path(__file__).with_name('model_trials.json').read_text(encoding='utf-8'))
    return [b for b in defaults if date.fromisoformat(b['date'])<=date.today()]


def _winner(blocks, candidates):
    if len(blocks)<3:
        return None
    # Quality first. Ties require strictly cheaper performance in every paired block.
    complete = [k for k in candidates if all(not b[k][0] and not b[k][1] for b in blocks)]
    if len(complete)==1:
        return complete[0]
    for k in complete:
        if all(b[k][2] is not None and b[other][2] is not None and b[k][2]<b[other][2]
               for b in blocks for other in complete if other!=k):
            return k
    return None


def choose(data, *, records=(), meter=None):
    _fields(data, ('pool','available','task'), ('only','current','estimates','comparisons','preferences'))
    approved = pool.validate_pool(data['pool'])
    task = data['task']
    _fields(task, CONTEXT+('risk',), ('unresolved',))
    _text(task['scope'],'Scope',256)
    _need(task['work'] in START and task['risk'] in ('normal','high')
          and task['role'] in ROLES and type(task.get('unresolved',False)) is bool,
          'Supply an assignment class, role, risk and any unresolved failure.')
    _need(isinstance(data['available'],list), 'Supply observed host pairs.')
    available = {settings(p) for p in data['available']}
    choices = {pair(c):c for c in approved['choices'] if pair(c) in available}
    _need(choices, 'No approved pair is available on this host.')
    estimates = data.get('estimates',{})
    preferences = data.get('preferences',{})
    _need(isinstance(estimates,dict) and isinstance(preferences,dict) and preferences.keys()<=START.keys(),
          'Supply estimates by choice and optional preferences by work class.')
    def target(work):
        if work in preferences:
            found = [key for key,c in choices.items() if c['id']==preferences[work]]
        else:
            found = [key for key in choices if key[0]==START[work]]
        return found[0] if len(found)==1 else None

    blocks = _blocks(task, _comparisons(data))
    # A gap shared by the entire field belongs to the task even for an untested expert.
    common = set().union(*(set.intersection(*(r[0] for r in b.values())) for b in blocks))
    paired = [b for b in blocks if choices.keys()<=b.keys()]
    work = task['work']
    elevated = task['risk']=='high' or task.get('unresolved',False)
    selected = target(work)
    def missing(key):
        return sorted(common.union(*(b[key][0] for b in blocks if key in b)))

    gaps = missing(selected)
    if 'only' in data:
        selected = settings(data['only'])
        _need(selected in choices, 'Requested exact pair unavailable or outside the approved pool.')
        _need('current' in data and settings(data['current'])==selected,
              'An all-model mandate also requires the receiving session to match.')
        basis = 'owner'
    elif len(approved['choices'])==1:
        selected, basis = next(iter(choices)), 'single'
    elif elevated or work=='complex':
        selected, basis = target('complex'), 'escalation'
    else:
        winner = _winner(paired, choices.keys())
        if winner:
            selected, basis = winner, 'paired'
        elif gaps or any(b[selected][1] for b in blocks if selected in b):
            selected, basis = target('complex') or selected, 'challenge'
        else:
            basis = 'starting'
    _need(selected in choices, 'No unique suitable approved and available pair. Preserve the assignment.')
    if basis!='challenge':
        gaps = missing(selected)
    else:
        gaps = sorted(set(gaps+missing(selected)))
    key = choices[selected]['id']
    estimate = estimates.get(key)
    probes = [PROBES[k] for k in gaps if k in PROBES] if task['scope']=='realtime-contact-motion' else []
    result = dict(pair=dict(zip(PAIR,selected)), basis=basis, counterexamples=probes,
                  matchedBlocks=len(blocks), pairedBlocks=len(paired), unresolvedChecks=gaps,
                  authorityGranted=False)
    if meter is not None:
        from .usage import allocate_start
        result['allocation'] = allocate_start(meter, task['role'], estimate)
    if task['role']=='coordination':
        # The account can select a lead before activation. Replacing a running lead
        # still needs the existing mandate and a host capable of handing off.
        current = settings(data['current']) if 'current' in data else None
        result['coordinatorAction'] = ('select_before_start' if current is None else
                                       'keep_current' if current==selected else 'handoff_required')
        return result
    pool._check_allowance(approved, records, estimate, actual=True)
    request = dict(choiceId=key, task=task['role']+' / '+task['scope']+' / '+work,
                   risk=task['risk']+' / '+basis+' / '+str(len(blocks))+' matched blocks',
                   budgetReason='One approved start. '+('Explicit estimate supplied.' if estimate else
                                                       'Cost unknown. Preserve remaining allowance.'))
    if estimate is not None:
        request['estimatedCost'] = estimate
    return dict(result, modelSelection=request)


def for_activity(spec, delivery, row):
    _fields(spec, ('deliveryId','scopeSha256','activities','available'),
            ('only','current','estimates','comparisons','preferences'))
    _need(spec['deliveryId']==delivery['id'] and spec['scopeSha256']==delivery['scopeSha256'],
          'Refresh the routing input for this delivery revision.')
    tasks = spec['activities']
    _need(isinstance(tasks,dict) and row['activityId'] in tasks, 'Supply the assignment context.')
    task = tasks[row['activityId']]
    _fields(task, ('scope','work','risk'), ('unresolved',))
    approved = delivery['executionPlan'].get('modelPool')
    _need(approved and row['delegationAllowed'], 'Child routing requires approved delegation and pool.')
    data = {k:v for k,v in spec.items() if k not in ('deliveryId','scopeSha256','activities')}
    role = 'review' if row['requiresIndependentReviewer'] else 'development'
    data.update(task=dict(task,role=role), pool=dict(approved,budget=pool.effective_budget(delivery)))
    return choose(data,records=delivery.get('activityReceipts',[]))
