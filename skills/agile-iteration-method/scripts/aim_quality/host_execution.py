# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/host_execution.py
"""Select a viable execution and verify local Codex returns through the app server.
Only activated assignments use the transport. Projections never start a session.
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from fractions import Fraction
import socket
from pathlib import Path

from .deferral import active_deliveries
from .review_proof import digest, is_review_task, require


AVAILABLE = {'current', 'background', 'local', 'fork', 'shareHistory', 'worktree',
             'remote', 'transfer', 'revision', 'return', 'budget', 'sandbox'}
NEEDS = {'overlap', 'longCheck', 'separate', 'history', 'buildConflict', 'isolatedFiles', 'sandbox'}
LIMITS = {'unknownStart', 'busyResource', 'missingProof'}


def _flags(host, key, known):
    values = host.get(key, [])
    if not isinstance(values, list) or any(not isinstance(v, str) or v not in known for v in values):
        raise ValueError(f'Use known host {key} only. Omit unsupported capabilities.')
    return set(values)


def choose(host, *, delegation, review=False, pinned=False, read_only=False):
    """Choose an actor and a workspace independently for one bounded assignment."""
    if not isinstance(host, dict) or not {'available'} <= host.keys() <= {'available', 'needs', 'limits', 'selected'}:
        raise ValueError('Supply live host availability and optional task needs and limits.')
    available = _flags(host, 'available', AVAILABLE)
    needs = _flags(host, 'needs', NEEDS)
    limits = _flags(host, 'limits', LIMITS)
    if 'unknownStart' in limits:
        raise ValueError('Reconcile the previous host attempt before retrying.')
    if 'busyResource' in limits:
        raise ValueError('Wait for the shared resource. Use sequential work.')
    if 'missingProof' in limits:
        raise ValueError('Required verification is unavailable. Hold this assignment.')
    if 'buildConflict' in needs:
        raise ValueError('Resolve shared build resources or use sequential work. File isolation alone is insufficient.')
    if 'sandbox' in needs and 'sandbox' not in available:
        raise ValueError('Required sandbox unavailable. A worktree cannot substitute for it.')

    def proposal(mode, reason, workspace='shared'):
        return dict(mode=mode, workspace=workspace, reason=reason, launched=False, authorityGranted=False)

    separate = review or pinned or 'separate' in needs
    current = 'current' in available and not separate
    overlap = 'overlap' in needs
    isolated = 'isolatedFiles' in needs
    if current and not isolated:
        if not overlap:
            return proposal('current', 'One session can complete and verify this assignment.')
        if read_only and 'longCheck' in needs and {'background', 'budget'} <= available:
            return proposal('background', 'Track the read-only check and collect its result in this session.')

    if delegation and 'budget' in available:
        workspace = 'worktree' if isolated else 'shared'
        if workspace == 'shared' or ('worktree' in available and not read_only and not review):
            if 'local' in available and 'history' not in needs:
                return proposal('local', 'Use a bounded handoff and check the returned work.', workspace)
            if not review and not pinned and 'history' in needs and {'fork', 'shareHistory'} <= available:
                return proposal('fork', 'The worker needs permitted session history.', workspace)
        if ('history' not in needs and {'remote', 'transfer', 'revision', 'return'} <= available
                and (separate or isolated or not current)):
            return proposal('remote', 'Verify the returned change on the assigned target.', 'remote')

    if current and not isolated:
        return proposal('current', 'No suitable parallel option. Continue sequentially in this session.')
    if review:
        raise ValueError('A separate independent reviewer with verified access is required.')
    raise ValueError('No permitted execution can meet the assignment, isolation and budget requirements.')


def validate_policy(activation, previous):
    policy = activation.get('hostExecution')
    if previous and 'hostExecution' in previous:
        require(policy == previous['hostExecution'], 'Preserve the bound host checks and turn ceiling.')
    if 'hostExecution' in activation:
        require(isinstance(policy, dict) and {'turns', 'reserve'} <= set(policy) <= {'turns','reserve','metered'}
                and type(policy.get('metered', False)) is bool
                and all(type(policy[k]) is int and policy[k] > 0 for k in ('turns','reserve'))
                and policy['turns'] >= policy['reserve'], 'Bind a turn limit and a positive closeout reserve.')


def check_meter(policy, meter):
    if not policy.get('metered'):
        return
    allocation = (meter or {}).get('allocation', {})
    require(allocation.get('action') in ('continue','protect_review') and
            Fraction(allocation.get('buffer', 0)) > 0 and allocation.get('accounted') is not None,
            'Reconcile measured usage and reserve coordination, integration and recheck before starting.')


def check_resources(claims):
    """Probe loopback TCP ports. Other devices and services require host inspection."""
    require(isinstance(claims, list) and all(isinstance(k, str) and
            re.fullmatch(r'[a-z][a-z0-9-]*:[a-z0-9./_-]{1,100}', k) for k in claims)
            and len(claims)==len(set(claims)), 'Inspect exclusive resources for this task and mode.')
    for key in claims:
        if key.startswith('port:'):
            value = key[5:]
            require(value.isdigit() and 0 < int(value) <= 65535 and str(int(value)) == value,
                    'Use a canonical TCP port number.')
            try:
                with socket.socket() as probe:
                    probe.bind(('127.0.0.1', int(value)))
            except OSError as exc:
                raise ValueError('Wait for shared resource ' + key) from exc


def select(delivery, task, request, facts):
    """Only expose methods the local adapter can actually inspect at dispatch."""
    policy = delivery.get('orchestrationActivation', {}).get('hostExecution')
    require(policy, 'Enable hostExecution at activation before using live host observations.')
    require(isinstance(facts, dict), 'Supply host observations.')
    methods = _flags(facts, 'available', AVAILABLE)
    # The generic selector can advise on other hosts. This transport cannot
    # attest a sandbox, remote, fork or background job from capability flags.
    methods &= {'current', 'local', 'worktree'}
    review = is_review_task(task)
    needs = _flags(facts, 'needs', NEEDS)
    used = sum(r.get('hostRun', {}).get('mode') != 'current'
               for r in delivery.get('activityReceipts', []))
    remaining = policy['turns'] - policy['reserve'] - used
    if remaining > (0 if review else 1):
        methods.add('budget')
    elif 'current' not in methods or review or 'separate' in needs:
        raise ValueError('Insufficient turns after review and closeout reserve.')
    inputs = {k:v for k,v in facts.items() if k != 'resources'}
    if not delivery['executionPlan'].get('parallelBenefit'):
        inputs['needs'] = sorted(needs - {'overlap'})
    inputs['available'] = sorted(methods)
    return choose(inputs, delegation=delivery['executionPlan']['delegationAllowed'],
                  review=review, pinned='modelSelection' in request, read_only=task['kind']=='read')


def _codex_path():
    # Only the calling environment can supply a transport. Never search the checkout or PATH.
    return os.environ.get('AIM_CODEX_EXECUTABLE') or os.environ.get('CODEX_APP_RUNTIME_CLI_PATH')


def automatic_policy(delivery, coordinator, explicit=None):
    """Bind the local reader on first activation, without creating spending authority."""
    plan = delivery['executionPlan']
    if not plan['delegationAllowed']:
        return explicit
    actual = os.environ.get('CODEX_THREAD_ID')
    if not actual:
        return explicit
    if actual != coordinator:
        from uuid import UUID
        try:
            UUID(coordinator)
        except ValueError:
            return explicit  # Symbolic non-Codex adapter.
        raise ValueError('Use the active Codex coordinator for this delivery.')
    activities = plan['activities']
    reviews = sum(is_review_task(a) for a in activities)
    if not reviews and not plan.get('parallelBenefit'):
        return explicit
    observed = codex_turn(coordinator, coordinator)
    require(observed and observed.get('id'), 'Cannot verify the active coordinator. Recheck local access.')
    graph = plan['orchestration']
    # Bound child reservations by the campaign attempts plus separate reviews.
    # This is an internal ceiling. The campaign, host and priced budgets still apply.
    starts = graph['policy']['checkpointAttemptBudget'] * len(graph['outcomes']) + reviews
    budget = plan.get('modelPool', {}).get('budget', {})
    # The model pool enforces its own current allowance, including scoped extensions.
    reserve = 3  # coordination, integration and recheck are never worker slots
    turns = starts + reserve
    if explicit is not None:
        validate_policy({'hostExecution': explicit}, None)
        turns = min(turns, explicit['turns'])
        reserve = max(reserve, explicit['reserve'])
    return dict(turns=turns, reserve=reserve,
                metered='costLimit' in budget or bool(explicit and explicit.get('metered')))


def codex_turn(session, coordinator):
    """Read local desktop history without resuming a thread or asking a model."""
    from aim_codex_bridge import AppServerClient, CodexBridgeError
    executable = Path(_codex_path() or '')
    require(os.environ.get('CODEX_THREAD_ID') == coordinator and executable.is_absolute()
            and executable.is_file() and os.access(executable, os.X_OK),
            'Need the active Codex coordinator and a trusted absolute Codex executable.')
    try:
        with AppServerClient(command=[str(executable), 'app-server', '--listen', 'stdio://']) as client:
            thread = client.request('thread/read', dict(threadId=session, includeTurns=False))['thread']
            require(thread['id'] == session and (session == coordinator or thread.get('parentThreadId') == coordinator),
                    'Codex session does not belong to this coordinator.')
            rows = client.request('thread/turns/list', dict(threadId=session, limit=1,
                                  sortDirection='desc', itemsView='summary'))['data']
            return rows[0] if rows else None
    except (OSError, CodexBridgeError, KeyError, TypeError, IndexError) as exc:
        raise ValueError('Could not verify this session through the local Codex app server.') from exc


def check_session(document, request):
    # A legacy start must also respect reservations made by a bound adapter.
    for delivery in active_deliveries(document):
        for record in delivery.get('activityReceipts', []):
            if (record['status']=='running' and record['session']==request.get('session')
                    and ('host' in request or 'hostRun' in record)):
                raise ValueError('The requested session is occupied. Wait or use a different permitted session.')


def check_start(repo, document, delivery, task, request, *, committing, scheduling=False):
    """Bind the proposed kind of actor to the existing start, never mint identity."""
    coordinator = delivery.get('orchestrationActivation', {}).get('coordinatorSession')
    if not coordinator or request.get('coordinatorSession') != coordinator:
        raise ValueError('Host selection requires the activated coordinator.')
    session = request.get('session')
    if is_review_task(task):
        writers = {a['id'] for a in delivery['executionPlan']['activities'] if a['kind'] == 'write'}
        if any(r['session'] == session and r['activityId'] in writers for r in delivery.get('activityReceipts', [])):
            raise ValueError('An implementation session cannot provide independent review.')
    choice = select(delivery, task, request, request['host'])
    resources = request['host'].get('resources')
    claims = resources.get(choice['mode']) if isinstance(resources, dict) else None
    check_resources(claims)
    for d in active_deliveries(document):
        for r in d.get('activityReceipts', []):
            if r['status']=='running':
                overlap = set(claims).intersection(r.get('hostRun', {}).get('resources', []))
                require(not overlap, 'Wait for shared resource ' + ', '.join(sorted(overlap)))
    choice['resources'] = sorted(claims)
    same = session == coordinator
    if same != (choice['mode'] in ('current', 'background')):
        raise ValueError(f"Recheck the actual session for {choice['mode']}. {choice['reason']}")
    if committing or 'selected' in request['host']:
        if request['host'].get('selected') != [choice['mode'], choice['workspace']]:
            raise ValueError('Recheck host selection and session before this start. ' + choice['reason'])
    if choice['workspace'] == 'worktree':
        from .isolation import check_target
        check_target(repo)
    if not scheduling:
        last = codex_turn(session, coordinator)
        require(same or not last or last.get('completedAt'), 'Reconcile the previous Codex turn before dispatch.')
        choice['priorTurn'] = last['id'] if last else None
    return choice


def dispatch_key(record):
    return digest({k:record[k] for k in ('scopeSha256','activityId','attempt','at','session','hostRun')})


def reserve(delivery, record, choice):
    record['hostRun'] = dict(mode=choice['mode'], workspace=choice['workspace'],
                             resources=choice['resources'], priorTurn=choice.get('priorTurn'),
                             coordinator=delivery['orchestrationActivation']['coordinatorSession'])
    record['dispatchId'] = dispatch_key(record)


def validate_run(delivery, record):
    run = record['hostRun']
    require(delivery.get('orchestrationActivation', {}).get('hostExecution') and
            set(run)=={'mode','workspace','resources','priorTurn','coordinator'} and
            record.get('dispatchId')==dispatch_key(record), 'Changed host reservation.')
    returned = record.get('hostReturn')
    if (record['status']=='running' or run['mode']=='current' or
            (record.get('hostStop')=='rejected' and 'hostReturn' not in record)):
        require('hostReturn' not in record, 'Unexpected host return.')
        return
    require(isinstance(returned,dict) and returned.get('turnId') and returned['turnId']!=run['priorTurn']
            and returned.get('dispatchId')==record['dispatchId']
            and returned.get('productSha256')==digest(record.get('sourceBindings', []))
            and type(returned.get('completedAt')) is int
            and (record['status']=='failed' or returned.get('messageId')),
            'Missing or stale Codex result binding.')


def confirm_return(delivery, receipt, bindings, *, failed=False, rejected=False):
    run = receipt['hostRun']
    require(run['coordinator']==delivery['orchestrationActivation']['coordinatorSession'],
            'The active coordinator must reconcile this attempt.')
    if run['mode']=='current':
        return
    turn = codex_turn(receipt['session'], run['coordinator'])
    if failed and rejected and 'heartbeat' not in receipt and (turn or {}).get('id')==run['priorTurn']:
        # An explicit host rejection before dispatch, with no observed worker
        # and unchanged host history. A timeout alone cannot take this path.
        return
    ended = ('completed','interrupted','failed') if failed else ('completed',)
    require(turn and turn.get('status') in ended and (failed or not turn.get('error'))
            and turn.get('id') and turn['id']!=run['priorTurn']
            and type(turn.get('completedAt')) is int and type(turn.get('startedAt')) is int
            and turn['completedAt']>=turn['startedAt'] >= int(datetime.fromisoformat(
                receipt['at'].replace('Z','+00:00')).timestamp()),
            'No fresh terminal Codex turn for this attempt. Keep the reservation.')
    returned = dict(turnId=turn['id'], completedAt=turn['completedAt'],
                    dispatchId=receipt['dispatchId'], productSha256=digest(bindings))
    if not failed:
        marker = 'AIM ' + receipt['dispatchId'] + ' ' + ' '.join(sorted(b['sha256'] for b in bindings))
        messages = [i for i in turn.get('items', []) if i.get('type')=='agentMessage']
        require(messages and messages[-1].get('id') and marker in messages[-1].get('text','').splitlines(),
                'Codex return does not match this dispatch and the integrated product.')
        returned['messageId'] = messages[-1]['id']
    receipt['hostReturn'] = returned
