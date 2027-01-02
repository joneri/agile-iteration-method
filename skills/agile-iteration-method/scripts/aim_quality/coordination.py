# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/coordination.py
"""Small event envelopes over the existing Native transaction and proof checks."""
from __future__ import annotations

from . import behavior, core_review, model_pool, write_scope
from .continuation import replay
from .files import fingerprint
from .review_proof import digest
from .scheduling import schedule
from .sizing import assignment_packages


TARGET = ('deliveryId', 'scopeSha256', 'coordinatorSession', 'activityId', 'session', 'attempt')


def journal(document, event):
    """Use the continuation journal so a lost reply never spends another start."""
    from aim_stories import fields
    fields(event, TARGET + ('operationId', 'event', 'data'))
    envelope = dict(operationId=event['operationId'], contextSha256=event['scopeSha256'], input=event)
    old = replay(document, envelope)
    return old, dict(version=1, operationId=event['operationId'], requestSha256=digest(envelope),
                     contextSha256=event['scopeSha256'], deliveryId=event['deliveryId'],
                     beforeRevision=document['revision'], afterRevision=document['revision']+1)


def _latest(delivery, key):
    return next((r for r in reversed(delivery.get('activityReceipts', [])) if r['activityId'] == key), None)


def _proof(repo, value):
    # Already-bound references must keep the caller's expected hash.
    return fingerprint(repo, value) if isinstance(value, str) else value


def resolve(repo, document, event):
    """Expand facts under the ledger lock. Never choose authority or invent a result."""
    from aim_stories import _by_id, fields, require, text, save_review_record, save_artifact

    delivery = _by_id(document, 'deliveries', event['deliveryId'])
    activation = delivery.get('orchestrationActivation', {})
    legacy_signal = (event["event"] in ("heartbeat", "stopped")
                     and "orchestration" not in delivery.get("executionPlan", {})
                     and event["coordinatorSession"] is None and event["scopeSha256"] == delivery["scopeSha256"])
    require(legacy_signal or activation and activation['coordinatorSession'] == event['coordinatorSession']
            and activation['scopeSha256'] == event['scopeSha256'] == delivery['scopeSha256'],
            'Event needs the current activated coordinator and scope.')
    key, attempt, session = event['activityId'], event['attempt'], event['session']
    receipt = _latest(delivery, key)
    require(type(attempt) is int and attempt > 0, 'Invalid event attempt.')
    target = dict(deliveryId=delivery['id'], activityId=key)
    kind, data = event['event'], event['data']
    actor = dict(session=session, coordinatorSession=event['coordinatorSession'])
    if kind == 'start':
        fields(data, ('actionKey',), ('modelSelection', 'dispatchId', 'reassessment', 'host'))
        require(attempt == (receipt['attempt']+1 if receipt else 1), 'Stale start attempt.')
        return 'activity', dict(target, **actor, status='running', **data)

    if kind == "stopped" and receipt and receipt["attempt"] != attempt:
        from .graph import earlier_writers
        receipt = next((r for r in earlier_writers(delivery)
                        if r["activityId"] == key and r["attempt"] == attempt), None)
    require(receipt and receipt['status'] == 'running' and receipt['attempt'] == attempt
            and receipt['session'] == session, 'Event target must be the exact running attempt.')
    target['attempt'] = attempt
    if kind == "heartbeat":
        from .progress import CONFIRMATION_WINDOW, timestamp
        from aim_stories import now
        fields(data, ("source", "observedAt"), ("agentId",))
        require(data["source"] in ("host", "worker"), "Require a worker or host confirmation.")
        if "agentId" in data:
            require(data["source"] == "host", "Only the host can attest an agent identity.")
            text(data["agentId"], "Host agent identity", 128)
        current, start, stamp = timestamp(now()), timestamp(receipt["at"]), timestamp(data["observedAt"])
        previous = timestamp(receipt.get("heartbeat", {}).get("observedAt"))
        require(start and stamp and start <= stamp <= current and current - stamp < CONFIRMATION_WINDOW
                and (not previous or stamp > previous), "Require a fresh, increasing observation time.")
        require(delivery["status"] in ("in_progress", "blocked")
                and receipt.get("reworkRevision", 0) == len(delivery.get("reworkHistory", [])),
                "Require the current rework round.")
        return "heartbeat", dict(target, signal=data)
    if kind == 'stopped':
        fields(data, ('source', 'state', 'writerStopped', 'reason'), ('modelObservation',))
        require(data['source'] == 'host' and data['state'] in ('cancelled', 'failed', 'rejected', 'terminated')
                and data['writerStopped'] is True, 'Require a terminal host event and confirmation of no surviving writer.')
        text(data['reason'], 'Observed reason', 1800)
        failure = dict(target, **actor, status='failed', reason='Host '+data['state']+' — '+data['reason'])
        if 'modelObservation' in data:
            failure['modelObservation'] = _proof(repo, data['modelObservation'])
        return 'activity', failure
    if kind == 'observed':
        fields(data, ('source','dispatchAccepted','model','reasoningEffort','actualCost'))
        report = dict(target, modelObservationVersion=1, session=session, scopeSha256=delivery['scopeSha256'], **data)
        return 'activity', dict(target, **actor, status='running', modelObservation=save_artifact(repo, report, 'model'))
    if kind == 'core':
        fields(data, ('sourcePaths','selfCheck'), ('evidence','response','sourceCommit'))
        check = data['selfCheck']
        fields(check, ('method','observed'))
        for value in check.values():
            text(value, 'Writer self-check')
        record = dict(target, scopeSha256=delivery['scopeSha256'], session=session, selfCheck=check)
        proof = save_artifact(repo, record, 'self-check')
        evidence = data.get('evidence', [])
        require(isinstance(evidence, list), 'Supply evidence as a list.')
        request = {k:v for k,v in data.items() if k in ('sourcePaths','response','sourceCommit')}
        return 'core-checkpoint', dict(target, **request, evidence=[proof]+[_proof(repo,r) for r in evidence])
    if kind == 'verdict':
        fields(data, ('checkpointSha256','reviewer','outcomeAssessment','findings'),
               ('implementers','notes','observations'))
        writers = {t['id'] for t in delivery['executionPlan']['activities'] if t['kind']=='write'}
        authors = sorted({r['session'] for r in delivery['activityReceipts'] if r['activityId'] in writers})
        request = dict(target, **data)
        request.setdefault('implementers', [dict(id=s, session=s) for s in authors])
        report = core_review.format_report(repo, delivery, request)
        return 'core-review', dict(target, checkpointSha256=data['checkpointSha256'],
                                   report=save_review_record(repo, report))
    if kind == 'done':
        fields(data, ('sourcePaths','evidence'), ('modelObservation',))
        require(isinstance(data['evidence'], list), 'Supply evidence as a list.')
        result = dict(target, **actor, status='completed', sourcePaths=data['sourcePaths'],
                      evidence=[_proof(repo, r) for r in data['evidence']])
        if 'modelObservation' in data:
            result['modelObservation'] = _proof(repo, data['modelObservation'])
        return 'activity', result
    raise ValueError('Unknown worker event.')


def event_result(repo, event, expected, *, meter=None):
    from aim_stories import execute, _by_id
    result = execute(repo, 'worker-event', event, expected, brief_graph=True, meter=meter)
    duplicate = result['idempotent']
    response = dict(storeSha256=result['storeSha256'], idempotent=duplicate, committed=not duplicate,
                    authorityGranted=False, target={k:event[k] for k in TARGET})
    if duplicate:
        return response
    if 'execution' in result:
        response['execution'] = result['execution']
    delivery = _by_id(result['document'], 'deliveries', event['deliveryId'])
    receipt = next(r for r in reversed(delivery["activityReceipts"])
                   if r["activityId"] == event["activityId"] and r["attempt"] == event["attempt"])
    response['status'] = receipt['status']
    if event['event'] == 'heartbeat':
        from .progress import liveness
        response['liveness'] = liveness(receipt, delivery=delivery)
    if 'modelSelection' in receipt:
        response['modelMismatch'] = model_pool.attempt_mismatch(receipt)
        if event['event'] == 'start':
            response['launchSettings'] = receipt['modelSelection']['spawnRequest']
        if 'modelObservation' in receipt:
            response['reportedModel'] = receipt['modelObservation']['model']
    task = _by_id(delivery['executionPlan'], 'activities', event['activityId'])
    if task['kind'] == 'write' and receipt['status'] == 'running':
        response['stage'] = core_review.stage(delivery, receipt)
        if event['event'] in ('start','observed'):
            packages = assignment_packages(delivery, receipt)
            if packages:
                response['workPackages'] = packages
        if response['stage'] == 'correct_core':
            response['regressions'] = list(behavior.prior_findings(repo, delivery, task['id']))
        if event['event'] == 'start':
            response['behaviorCases'] = behavior.node_cases(delivery, task['id'])
        checkpoints = core_review.checkpoints(delivery, receipt)
        if checkpoints:
            response['checkpointSha256'] = digest(checkpoints[-1])
    return response


def _handoff_source(document, delivery_ids):
    from aim_stories import _by_id, require
    from .deferral import is_deferred
    require(delivery_ids and len(delivery_ids)==1, 'Select exactly one Native delivery.')
    delivery = _by_id(document, 'deliveries', delivery_ids[0])
    require(delivery.get('orchestrationActivation') and delivery['status']=='in_progress'
            and not is_deferred(document, delivery), 'Select an active Native delivery.')
    return delivery


def handoff(repo, delivery_ids, source, resume):
    """Send only a content address into a fresh context. No worker or authority transfer."""
    from aim_stories import load, require
    from .source_request import publish, read_record
    result = dict(authorityGranted=False, committed=False)
    if delivery_ids:
        require(source is None and resume is None, 'Use pulse to resume an existing delivery.')
        document, token = load(repo, live_id=delivery_ids[0])
        delivery = _handoff_source(document, delivery_ids)
        return dict(result, storeSha256=token, resumeArgs=['pulse','--repo','.', '--delivery-id',
                    delivery['id'], '--resume-from', digest(delivery)])
    if resume:
        require(source is None, 'Do not supply a new request when resuming.')
        ref = dict(path='.aim/request-'+resume+'.json', sha256=resume)
        return dict(result, source=read_record(repo, ref), sourceRequest=ref)
    ref = publish(repo, source)
    return dict(result, resumeArgs=['handoff','--repo','.', '--resume-from',ref['sha256']])


def pulse(repo, *, slots, delivery_ids, selections=None, since=None, cost=None, resume=None, caller=None, routing=None, host=None):
    """Project only material changes. The host supplies events, never a timer."""
    from aim_stories import load, require
    document, token = load(repo, check_evidence=False)
    deliveries = {d['id']:d for d in document['deliveries'] if not delivery_ids or d['id'] in delivery_ids}
    if callable(cost):
        scoped = [d for d in deliveries.values() if delivery_ids or d['status'] not in ('accepted','cancelled', 'completed')]
        cost = cost(scoped, caller is not None)
    wave = schedule(repo, slots=slots, delivery_ids=delivery_ids, selections=selections,
                    caller=caller, routing=routing, meter=cost, host=host)
    require(token == wave['storeSha256'], 'Stale projection. Recompute after the concurrent update.')
    if resume is not None:
        from .source_request import read_context
        require(not wave.get('relayOnly'), 'Only the active coordinator resumes this assignment.')
        require(since is None, 'Start with a fresh pulse when receiving a handoff.')
        delivery = _handoff_source(document, delivery_ids)
        require(resume == digest(delivery), 'Stale handoff. Refresh the selected delivery.')
        read_context(repo, delivery)
        pool = delivery['executionPlan'].get('modelPool')
        brief = dict(goal=delivery['goal'], scopeSha256=delivery['scopeSha256'],
                     coordinatorSession=delivery['orchestrationActivation']['coordinatorSession'],
                     requestContext=delivery.get('requestContext'),
                     modelPool=dict(pool, budget=model_pool.effective_budget(delivery)) if pool else None)
    summaries, running = [], []
    for key, d in deliveries.items():
        if 'orchestration' not in d.get('executionPlan', {}):
            continue
        if not delivery_ids and d['status'] in ('accepted', 'cancelled', 'completed'):
            continue
        latest = {r['activityId']:r for r in d.get('activityReceipts', [])}
        item = dict(deliveryId=key, status=d['status'], completed=sum(r['status']=='completed' for r in latest.values()),
                    activities=len(d['executionPlan']['activities']))
        findings = behavior.integrated_findings(d)
        if findings:
            item['integratedRegressions'] = list(findings)
        pool = d['executionPlan'].get('modelPool')
        if pool:
            item['childAllowance'] = model_pool.usage(dict(pool, budget=model_pool.effective_budget(d)),
                                                       d.get('activityReceipts', []))
        summaries.append(item)
    current = None
    for row in wave['running']:
        d = deliveries[row['deliveryId']]
        receipt = _latest(d, row['activityId'])
        stage = core_review.stage(d, receipt) if row['kind']=='write' else 'assigned_work'
        wait = {'independent_core_review':'independent_review', 'ready_to_expand':'expand_core',
                'correct_core':'correction', 'usable_core':'writer_self_check'}.get(stage, 'result')
        item = {k:row[k] for k in TARGET}
        item["liveness"] = row["liveness"]
        item.update(stage=stage, waitFor='resolve_stale_inputs' if row['status']=='stale' else wait)
        if row['kind'] == 'write':
            if current is None and 'writeBaseline' in receipt:
                current = write_scope.snapshot(repo)
            scope = write_scope.inspect(repo, document, receipt, row['paths'], current)
            item['writeScope'] = scope
            if scope.get('outside') and row['status'] != 'stale':
                item['waitFor'] = 'reconcile_writes'
            item['behaviorCases'] = behavior.node_cases(d, row['activityId'])
            packages = assignment_packages(d, receipt)
            if packages:
                item['workPackages'] = packages
            item['regressions'] = list(behavior.prior_findings(repo, d, row['activityId']))
        if d['status'] == 'blocked':
            item['waitFor'] = 'resolve_block'
        if 'modelSelection' in receipt:
            selected = receipt['modelSelection']
            observed = receipt.get('modelObservation', model_pool.unknown_observation())
            item.update(requestedModel=selected['requested']['model'], reportedModel=observed['model'])
            item.update(reportedEffort=observed['reasoningEffort'], dispatchAccepted=observed['dispatchAccepted'])
            if model_pool.attempt_mismatch(receipt):
                item['waitFor'] = 'resolve_model_mismatch'
        checks = core_review.checkpoints(d, receipt)
        if checks:
            item.update(checkpointSha256=digest(checks[-1]), files=len(checks[-1]['sourceBindings']))
            reviews = core_review.reviews(d, checks[-1])
            if reviews:
                item['review'] = reviews[-1]['report']
        running.append(item)
    ready = []
    for row in wave['ready']:
        prev = _latest(deliveries[row['deliveryId']], row['activityId'])
        plan = deliveries[row['deliveryId']]['executionPlan']
        task = next(n for n in plan['orchestration']['nodes'] if n['id']==row['activityId'])
        ready.append(dict(row, attempt=prev['attempt']+1 if prev else 1,
                          behaviorCases=task.get('behaviorCases', []),
                          regressions=list(behavior.prior_findings(repo, deliveries[row['deliveryId']], task['id'])),
                          proofExpectations=task['proofExpectations']))
    blocked = [{k:w[k] for k in ('deliveryId','activityId','reason') if k in w} for w in wave['waiting']]
    state = dict(deliveries=summaries, ready=ready, running=running, waiting=blocked)
    if wave.get('relayOnly'):
        state.update(relayOnly=wave['relayOnly'], relayAction='Forward user messages or final status only. No polling.')
    # Routine meter ticks must not turn event-driven coordination into polling.
    meter = None
    if cost is not None:
        meter = {k:cost[k] for k in ('signals','comparisonBasis','unit','asOf','coverage')}
        meter['unpriced'] = bool(cost['total']['unpriced'])
        if 'allocation' in cost:
            meter['allocation'] = cost['allocation']['action']
    cursor = digest([state,meter])
    if cost is not None:
        state['usage'] = cost
    reply = dict(storeSha256=token, cursor=cursor, changed=cursor!=since, authorityGranted=False, committed=False)
    if resume is not None:
        reply['brief'] = brief
    # A missing commitment or depleted budget needs attention before a long wait.
    needs_budget_check = meter and meter.get('allocation') in ('reconcile', 'pause')
    if running and not ready and not needs_budget_check and all(
            r['waitFor'] in ('writer_self_check', 'result', 'correction') for r in running):
        reply['wait'] = dict(action='wait_for_event', timeoutMs=3600000,
                             resumeOn=['result', 'message', 'blocker', 'capacity', 'budget', 'interruption'])
    if since != cursor:
        reply.update(state)
        if ready and host is None:
            reply['hostCheck'] = 'Check live tools and authority before dispatch. Use the active plan. Supply checked capabilities and resources for bound assignments.'
    return reply


def wait_for_change(repo, since, seconds, project, watch=()):
    """Fallback for hosts with a separate ledger publisher and no event inbox."""
    import math
    from pathlib import Path
    import time
    from aim_stories import FILE, require

    require(since and math.isfinite(seconds) and 0 < seconds <= 3600,
            'Use --since with a finite wait of up to 3600 seconds.')
    paths = [Path(repo) / FILE, *watch]

    def version():
        stamps = [path.stat() for path in paths]
        return [(s.st_ino, s.st_mtime_ns, s.st_size) for s in stamps]

    deadline = time.monotonic() + seconds
    previous, delay = None, .05
    while True:
        current = version()
        remaining = deadline - time.monotonic()
        if previous != current or remaining <= 0:
            reply = project()
            if reply['changed'] or 'wait' not in reply:
                return reply
            if remaining <= 0:
                return dict(reply, timedOut=True)
            previous, delay = current, .05
        time.sleep(min(delay, remaining))
        delay = min(2, delay * 2)


def stage_plan(repo, data):
    """Compile inspected boundaries and the actual request into one ordinary plan."""
    from aim_stories import fields, require
    from .orchestration import auto_plan
    from .source_request import publish

    fields(data, ('boundaries','delivery','source','outcomeCriteria'), ('catalog','modelPool'))
    boundaries = data['boundaries']
    fields(boundaries, ('stories','outcomes','policy','coordinator'))
    plan = auto_plan(**boundaries)
    if 'modelPool' in data:
        plan['modelPool'] = model_pool.validate_pool(data['modelPool'])
    delivery = data['delivery']
    fields(delivery, ('id','title','goal','qualityPlan','planEvidence'),
           ('deliveryPolicy','planApprovalRequested','qualityGoals'))
    require(isinstance(delivery['planEvidence'],list), 'Supply plan evidence as a list.')
    from .source_request import read_record
    source = data['source']
    if isinstance(source, dict) and set(source) == {'path','sha256'}:
        read_record(repo, source)
    else:
        source = publish(repo, source)
    return dict(delivery, storyIds=[s['id'] for s in boundaries['stories']],
                planEvidence=[_proof(repo,ref) for ref in delivery['planEvidence']],
                requestContext=dict(sourceRequest=source,
                                    outcomeCriteria=data['outcomeCriteria']), executionPlan=plan)


def stage_result(repo, data, expected):
    from aim_stories import execute, _by_id
    result = execute(repo, 'stage-plan', data, expected)
    delivery = _by_id(result['document'], 'deliveries', data['delivery']['id'])
    return dict(storeSha256=result['storeSha256'], deliveryId=delivery['id'],
                scopeSha256=delivery['scopeSha256'], status=delivery['status'],
                activities=delivery['executionPlan']['activities'], committed=True, authorityGranted=False)
