# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/usage.py
"""Read-only delivery telemetry. Never grants budget, dispatch or billing authority."""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

from .model_pool import _amount, _display, _fields, _need, _text

ROLES = ('coordination', 'development', 'review')
METER_ROLES = ROLES + ('handoff',)
COUNTERS = ('inputTokens', 'cachedInputTokens', 'outputTokens')


def _validate_counts(counts):
    _need(all(type(n) is int and n >= 0 for n in counts) and counts[0] >= counts[1],
          'Invalid or reset counters. Supply a fresh scoped baseline for this turn.')


def codex_turn(role, session, turn, filename):
    """Opt-in local export. Only attribute deltas inside the named turn."""
    path = Path(filename)
    _need(path.is_file() and not path.is_symlink(), 'Select a regular host export.')
    previous, counters = (0,0,0), [0,0,0]
    identified = active = measured = False
    model = None
    with path.open('rb') as source:
        for line in source:
            # Skip unrelated records (including potentially large media).
            if not any(k in line[:256] for k in (b'"session_meta"', b'"turn_context"', b'"token_count"')):
                continue
            record = json.loads(line)
            kind, p = record['type'], record['payload']
            if kind == 'session_meta':
                _need(not identified and p['id']==session, 'Host export has a different session.')
                identified = True
            elif kind == 'turn_context':
                if active and p.get('turn_id') != turn:
                    break
                active = p.get('turn_id') == turn
                if active:
                    _need(identified and (model is None or model == p['model']),
                          'Ambiguous turn model or missing session metadata.')
                    model = p['model']
            elif kind == 'event_msg' and p.get('type') == 'token_count':
                usage = (p.get('info') or {}).get('total_token_usage')
                if not usage:
                    continue
                current = tuple(usage[k] for k in ('input_tokens','cached_input_tokens','output_tokens'))
                _validate_counts(current)
                if active:
                    delta = [new-old for new,old in zip(current,previous)]
                    _validate_counts(delta)
                    counters = [n+m for n,m in zip(counters,delta)]
                    measured = measured or any(delta)
                previous = current
    _need(model, 'Named turn missing from the export or has no model.')
    if not measured:
        return dict(role=role, session=session, turn=turn, model=model)
    return dict(role=role, session=session, turn=turn, model=model, **dict(zip(COUNTERS,counters)))


def _counters(sample):
    n, cached, output = (sample[key] for key in COUNTERS)
    _validate_counts((n, cached, output))
    return n-cached, cached, output


def _snapshots(samples):
    """A session/turn is one stream. Repeated exports replace, never add."""
    latest, floors = {}, {}
    for row in samples:
        _fields(row, ('session','turn','role','model')+COUNTERS, ('reportedCost',))
        for key in ('session','turn','model'):
            _text(row[key], key)
        _need(row['role'] in METER_ROLES, 'Unknown work role.')
        key = row['session'], row['turn']
        prior = latest.get(key)
        counts = _counters(row)
        if prior:
            _need((prior['role'], prior['model']) == (row['role'], row['model'])
                  and all(x>=y for x,y in zip(counts,_counters(prior))), 'Conflicting or reset usage stream.')
        if row.get('reportedCost') is not None:
            amount = _amount(row['reportedCost'])
            _need(amount >= floors.get(key,0), 'Reported cost moved backwards.')
            floors[key] = amount
        elif prior and counts == _counters(prior) and prior.get('reportedCost') is not None:
            row = dict(row, reportedCost=prior['reportedCost'])
        latest[key] = row
    return list(latest.values()), floors


def _check_run(run, streams):
    """An explicit roster can identify turns that have no counters at all."""
    _fields(run, ('coordinatorSession','receivingSession','turns'))
    lead, origin = run['coordinatorSession'], run['receivingSession']
    _text(lead, 'Coordinator')
    _text(origin, 'Receiver')
    _need(isinstance(run['turns'],list), 'Supply the expected turns.')
    roster = {}
    for row in run['turns']:
        _fields(row, ('session','turn','role'))
        for k in ('session','turn'):
            _text(row[k], k)
        key = row['session'], row['turn']
        role = row['role']
        _need(role in METER_ROLES and key not in roster, 'Duplicate or invalid scoped turn.')
        _need(role!='coordination' or key[0]==lead, 'Only one coordinator may own the run.')
        roster[key] = role
    _need(any(k[0]==lead and v=='coordination' for k,v in roster.items()), 'Include coordination.')
    _need(origin==lead or any(k[0]==origin and v=='handoff' for k,v in roster.items()),
          'Include setup and reporting by the receiving session.')
    for row in streams:
        key = row['session'], row['turn']
        _need(roster.pop(key,None)==row['role'], 'Usage outside the declared turn roster.')
    return [dict(session=s,turn=t,role=r) for (s,t),r in roster.items()]


def _absent_sessions(deliveries, streams, repo):
    """Backstop handoff and worker omissions using already-bound Native identities."""
    from .review_proof import is_review_task
    from .source_request import read_context
    seen = {(r['session'],r['role']) for r in streams}
    required = set()
    for d in deliveries:
        activation = d.get('orchestrationActivation')
        if not activation:
            continue
        lead = activation['coordinatorSession']
        origin = activation.get('ownership',{}).get('receivingSession',lead)
        required.add((lead,'coordination'))
        # A newly created thread may legitimately be both receiver and coordinator.
        # The original user thread still paid for launch and any later supervision.
        source = read_context(repo,d) if repo is not None else None
        origins = {origin}
        if source:
            origins.add(source['request']['threadId'])
        required.update((s,'handoff') for s in origins if s!=lead)
        tasks = {a['id']:a for a in d['executionPlan']['activities']}
        for receipt in d.get('activityReceipts',[]):
            session = receipt['session']
            if session!=lead:
                role = 'review' if is_review_task(tasks[receipt['activityId']]) else 'development'
                required.add((session,role))
    return [dict(session=s,role=r) for s,r in sorted(required-seen)]


def summarize(data, turns=(), *, deliveries=(), repo=None):
    _fields(data, ('unit', 'asOf', 'rates'), ('samples', 'budgets', 'run', 'allocation'))
    _text(data['unit'], 'Cost unit', 64)
    _text(data['asOf'], 'Rate version')
    rates, budgets = data['rates'], data.get('budgets', {})
    _need(isinstance(rates, dict) and isinstance(budgets, dict) and budgets.keys() <= set(METER_ROLES+('total','team')),
          'Supply rates by model and optional role or total budgets.')
    pricing = {}
    for model, values in rates.items():
        _need(isinstance(values,list) and len(values)==3, 'Supply uncached, cached and output rates per million.')
        pricing[model] = [_amount(n) for n in values]
    samples = data.get('samples', [])
    _need(isinstance(samples,list), 'Supply a list of measured turn counters.')
    exports = []
    for role, session, turn, path in turns:
        _need(role in METER_ROLES, 'Unknown work role.')
        exports.append(codex_turn(role, session, turn, path))
    # Check every observation before coalescing. An empty later log must
    # neither erase an earlier count nor move the turn to a different role.
    rows, floors = _snapshots(samples + [s for s in exports if 'inputTokens' in s])
    measured = {(s['session'],s['turn']) for s in rows}
    missing_by_turn = {}
    for stream in exports:
        if 'inputTokens' in stream:
            continue
        key = stream['session'],stream['turn']
        _need(key not in measured and missing_by_turn.get(key,stream)==stream, 'Conflicting empty turn export.')
        missing_by_turn[key] = stream
    missing = list(missing_by_turn.values())
    if 'run' in data:
        missing.extend(_check_run(data['run'], rows+missing))
    missing.extend(_absent_sessions(deliveries, rows+missing, repo))
    signals = [role+':missing_counters' for role in METER_ROLES if any(s['role']==role for s in missing)]

    def totals(role, group):
        estimate, reported = Fraction(0), Fraction(0)
        tokens = unpriced = unreported = 0
        for row in group:
            counts = _counters(row)
            tokens += sum(counts)
            if row['model'] in pricing:
                estimate += sum(n*price for n,price in zip(counts,pricing[row['model']])) / 1000000
            else:
                unpriced += 1
            if row.get('reportedCost') is None:
                unreported += 1
            else:
                reported += _amount(row['reportedCost'])
        known = [floors[(s['session'],s['turn'])] for s in group if (s['session'],s['turn']) in floors]
        floor = sum(known,Fraction(0))
        absent = sum(role in ('total',s['role']) or (role=='team' and s['role'] in ROLES)
                     for s in missing)
        result = dict(turns=len(group), unmeasuredTurns=absent,
                      tokens=tokens if group and not absent else None,
                      knownEstimate=_display(estimate) if len(group)>unpriced else None,
                      estimated=_display(estimate) if group and not unpriced and not absent else None,
                      reportedCost=_display(reported) if group and not unreported and not absent else None,
                      reportedCostFloor=_display(floor) if known else None,
                      unpriced=unpriced, unreported=unreported)
        if role in budgets:
            limit = _amount(budgets[role])
            result['budget'] = _display(limit)
            # Known subtotals can already trigger an advisory. Never infer headroom.
            if len(group)>unpriced or known:
                high = max(estimate,floor)
                if high >= limit:
                    signals.append(role+':over_budget')
                elif high*5 >= limit*4:
                    signals.append(role+':near_budget')
        return result

    roles = {role:totals(role,[s for s in rows if s['role']==role]) for role in ROLES}
    if any(s['role']=='handoff' for s in rows + missing) or 'handoff' in budgets:
        roles['handoff'] = totals('handoff', [s for s in rows if s['role']=='handoff'])
    team = totals('team', [s for s in rows if s['role'] in ROLES])
    total = totals('total', rows)
    lead, dev = roles['coordination'], roles['development']
    basis = next((key for key in ('reportedCost','estimated')
                  if lead[key] is not None and dev[key] is not None), None)
    if basis and Fraction(lead[basis]) > Fraction(dev[basis]):
        signals.append('coordination_exceeds_development')
    startup = roles.get('handoff', {})
    for key in ('reportedCost','estimated'):
        if all(r.get(key) is not None and not r['unmeasuredTurns'] for r in (startup, lead, dev)):
            if Fraction(startup[key]) > Fraction(lead[key]) + Fraction(dev[key]):
                signals.append('handoff_exceeds_coordination_and_development')
            break
    result = dict(team=team, comparisonBasis=basis, unit=data['unit'], asOf=data['asOf'], roles=roles, total=total, signals=signals,
                coverage=('missing_counters' if missing else 'declared_turns' if 'run' in data else 'supplied_turns_only'), billingVerified=False, authorityGranted=False)
    if 'allocation' in data:
        result['allocation'] = _allocate(data, deliveries, rows, floors, missing, pricing)
    return result


def _allocate(data, deliveries, rows, floors, missing, pricing):
    """Share actual headroom. Keep the review floor and closeout margin separate."""
    from .review_proof import is_review_task
    spec = data['allocation']
    _fields(spec, ('reviewReserve','buffer'), ('outstanding',))
    _need('total' in data.get('budgets',{}), 'Allocation requires a total budget.')
    limit = _amount(data['budgets']['total'])
    reserve, buffer = _amount(spec['reviewReserve']), _amount(spec['buffer'])
    outstanding = spec.get('outstanding', {})
    _need(isinstance(outstanding,dict), 'Supply remaining commitments by active session.')
    covered = {r['session']:r['role'] for r in rows}
    unknown = bool(missing or not rows)
    used = dict.fromkeys(METER_ROLES, Fraction(0))
    for row in rows:
        key = row['session'],row['turn']
        rate = pricing.get(row['model'])
        if rate is None and row.get('reportedCost') is None:
            unknown = True
            continue
        estimate = sum(n*p for n,p in zip(_counters(row),rate))/1000000 if rate else 0
        used[row['role']] += max(estimate,floors.get(key,0))
    spent = sum(used.values())
    for session, commitment in outstanding.items():
        _text(session,'Active session')
        _fields(commitment, ('role','remaining'))
        role = commitment['role']
        _need(role in METER_ROLES and covered.get(session,role)==role, 'Mismatched commitment role.')
        used[role] += _amount(commitment['remaining'])
    for delivery in deliveries:
        tasks = {a['id']:a for a in delivery['executionPlan']['activities']}
        for receipt in delivery.get('activityReceipts', []):
            if receipt['status']!='running':
                continue
            session = receipt['session']
            if session not in outstanding:
                unknown = True
            elif is_review_task(tasks[receipt['activityId']]):
                _need(outstanding[session]['role']=='review', 'Expected review commitment.')
    available = max(0, limit - buffer - sum(used.values()))
    protected = max(0, reserve - used['review'])
    work = max(0, available - protected)
    action = ('reconcile' if unknown else 'pause' if not available else
              'protect_review' if not work else 'continue')
    return dict(action=action, buffer=_display(buffer), committed=_display(sum(used.values())-spent),
                accounted=None if unknown else _display(spent),
                protectedReview=None if unknown else _display(protected),
                availableForWork=None if unknown else _display(work),
                availableForReview=None if unknown else _display(available))


def allocate_start(meter, role, estimate, *, planned=0, planned_review=0):
    """Price one proposed increment including earlier starts in this same wave."""
    from .model_pool import _cost
    plan = meter.get('allocation')
    _need(plan and plan['action']!='reconcile', 'Resolve missing counters, prices or commitments before allocation.')
    _need(estimate is not None, 'Supply an estimate for a budgeted assignment.')
    cost = _cost(estimate)
    _need(estimate['unit']==meter['unit'], 'Estimate and total budget units differ.')
    remaining = Fraction(plan['availableForReview']) - planned
    if role!='review':
        remaining -= max(0,Fraction(plan['protectedReview'])-planned_review)
    _need(remaining>0 and cost<=remaining, 'Insufficient budget after commitments and review reserve.')
    return dict(unit=meter['unit'], available=_display(remaining), estimate=_display(cost))
