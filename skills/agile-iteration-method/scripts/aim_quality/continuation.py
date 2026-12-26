# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/continuation.py
"""One state-derived continuation action, with exact request retry identity.

This selects supported operations; it never launches agents, supplies an owner
answer, expands resources or proves semantic independence of new work.
"""
from __future__ import annotations
import copy
import re
from .deferral import active_deliveries, delivery_choices, is_deferred, context as focus_context, projection
from .review_proof import digest
from .source_request import read_context, verify_projected_request


def need(value,message):
    if not value:raise ValueError(message)


def fields(value,required,optional=()):
    need(isinstance(value,dict) and set(required)<=set(value)<=set(required)|set(optional),
         'Continuation has missing or unsupported fields.')


def replay(document,request):
    fields(request,('operationId','contextSha256','input'),('selection',))
    need(isinstance(request['operationId'],str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}',request['operationId']),
         'Continuation requires a bounded stable operationId.')
    need(isinstance(request['contextSha256'],str) and re.fullmatch('[0-9a-f]{64}',request['contextSha256'])
         and isinstance(request['input'],dict),'Invalid continuation context/input.')
    old=next((r for r in document.get('continuationReceipts',[]) if r['operationId']==request['operationId']),None)
    if old:need(old['requestSha256']==digest(request),'Continuation operationId already identifies different input.')
    return old


def validate(document):
    seen=set()
    for r in document.get('continuationReceipts',[]):
        fields(r,('version','operationId','requestSha256','contextSha256','action','deliveryId','beforeRevision','afterRevision','at'))
        need(type(r['version']) is int and r['version']==1 and r['operationId'] not in seen,
             'Invalid or duplicate continuation receipt.')
        need(type(r['beforeRevision']) is int and r['afterRevision']==r['beforeRevision']+1
             and r['afterRevision']<=document['revision'],'Invalid continuation revision.')
        seen.add(r['operationId'])


def _original_request(repo, delivery, graph):
    """Reuse only the current projection's verified source, never a previous preview."""
    if delivery is None:
        return None
    if graph and graph["activities"]:
        need(graph.get("deliveryId") == delivery["id"] and graph.get("scopeSha256") == delivery["scopeSha256"],
             "Delivery graph does not match the approved scope.")
        context = delivery.get("requestContext")
        tasks = {task["id"]: task for task in delivery.get("executionPlan", {}).get("activities", [])}
        original = None
        for activity in graph["activities"]:
            assignment = activity.get("assignment")
            if assignment is None:  # Legacy phase graphs have no assignment to reuse.
                continue
            task = tasks.get(activity["id"])
            need(task and isinstance(assignment, dict) and assignment.get("deliveryId") == delivery["id"]
                 and assignment.get("activityId") == activity["id"]
                 and all(assignment.get(key) == task.get(key, []) for key in
                         ("role", "paths", "storyIds", "dependsOn", "skills"))
                 and assignment.get("scopeSha256") == delivery["scopeSha256"],
                 "Assignment does not match the approved activity scope.")
            if context is None and "originalRequest" not in assignment and "requestContext" not in assignment:
                continue
            need(context and assignment.get("requestContext") == context and "originalRequest" in assignment,
                 "Assignment does not match the original request context.")
            if original is None:
                original = assignment["originalRequest"]
                verify_projected_request(repo, delivery, original)
            else:
                other = assignment["originalRequest"]
                need(original == other and type(other["version"]) is int, "Inconsistent original request across assignments.")
        if original is not None:
            return copy.deepcopy(original)
    return read_context(repo, delivery)


def _latest_receipt(delivery, activity):
    return next(r for r in reversed(delivery["activityReceipts"]) if r["activityId"] == activity["id"])


def _repair_target(delivery, activity):
    receipt = _latest_receipt(delivery, activity)
    return dict(deliveryId=delivery["id"], activityId=activity["id"], attempt=receipt["attempt"],
                receiptSha256=digest(receipt),
                coordinatorSession=delivery["orchestrationActivation"]["coordinatorSession"])


def _running_action(delivery, activity):
    from .core_review import stage, checkpoints

    receipt = _latest_receipt(delivery, activity)
    target = dict(deliveryId=delivery["id"], activityId=activity["id"], attempt=receipt["attempt"])
    if activity["status"] == "stale":
        target.update(status="failed", session=receipt["session"])
        return ("activity", target,
                "Confirm this host attempt has ended, then supply its actual failure reason. "
                "Its inputs changed while it ran. Continue the same delivery to refresh its prerequisites and independent review.")

    current = stage(delivery, receipt) if activity["kind"] == "write" else "assigned_work"
    if current in {"usable_core", "correct_core"}:
        return ("core-checkpoint", target,
                "Publish the usable core and observations. Reproduce open material findings on the "
                "reviewed source first. Include failing and passing probe refs with the response.")
    if current in {"independent_core_review", "ready_to_expand"}:
        target["checkpointSha256"] = digest(checkpoints(delivery, receipt)[-1])
        if current == "independent_core_review":
            return ("core-review", target,
                    "The separate continuing Reviewer assesses this immutable core against the original request.")
        return ("expand-core", target,
                "Passed independent core review permits expansion in this same writer attempt.")
    target.update(status="completed", session=receipt["session"])
    return "activity", target, "Complete the actual running assignment with current product and proof."


def _work_action(delivery, graph):
    """Offer one action. A preview never releases a running attempt's slot."""
    target = {"deliveryId": delivery["id"]}
    if not graph["configured"]:
        return ("review", target,
                "Legacy workflow: preserve its original contract; early workflow control is unassessed.")

    nodes = {a["id"]: a for a in graph["activities"]}
    if graph["runningIds"]:
        # A stale sibling still owns its paths, even when another worker is healthy.
        running = [nodes[i] for i in graph["runningIds"]]
        selected = next((a for a in running if a["status"] == "stale"), running[0])
        return _running_action(delivery, selected)
    repair = next((a for a in nodes.values() if a.get("canRepairProof")), None)
    if repair:
        return ("repair-review", _repair_target(delivery, repair),
                "If only proof changed, publish its actual finalized handoff and repair it; "
                "ordinary recovery gates still check product, prerequisites and all unrelated work.")
    if graph["recommendedIds"]:
        target.update(activityId=graph["recommendedIds"][0], status="running")
        if "orchestrationActivation" in delivery:
            target["coordinatorSession"] = delivery["orchestrationActivation"]["coordinatorSession"]
        return ("activity", target, "Use dispatch-check and record this exact assignment before host work. "
                "A retry binds fresh proof to the same delivery and consumes its remaining authorized allowance.")
    if nodes and all(a["status"] == "completed" for a in nodes.values()):
        return "review", target, "Enter integrated review with current product bindings and independent core evidence."
    reasons = dict.fromkeys(b["reason"] for b in graph["blockers"])
    return None, target, "Resolve the current blocker within the original mandate. " + " ".join(reasons)


def _handoff(delivery, graph, action, template):
    activity = next((a for a in graph["activities"] if a["id"] == template.get("activityId")), None)
    if not activity or action != "core-review":
        return activity["assignment"] if activity else None
    from .core_review import checkpoints
    from .skills import BASE_SKILLS
    receipt = _latest_receipt(delivery, activity)
    checkpoint = checkpoints(delivery, receipt)[-1]
    writer = activity["assignment"]
    # Keep the writer's target identity. Never pass on its edit, skill or spawn instructions.
    result = {k: copy.deepcopy(writer[k]) for k in (
        "deliveryId", "scopeSha256", "activityId", "goal", "storyIds", "stories", "checks",
        "sharedRequirements", "projectChecks", "projectExclusions", "originalRequest", "requestContext", "stage", "actionKey"
    ) if k in writer}
    result.update(role="reviewer", attempt=receipt["attempt"], writerSession=receipt["session"],
                  checkpointSha256=template["checkpointSha256"],
                  paths=[ref["path"] for ref in checkpoint["sourceBindings"]],
                  sourceBindings=copy.deepcopy(checkpoint["sourceBindings"]),
                  evidence=copy.deepcopy(checkpoint["evidence"]),
                  skillsToResolve=[BASE_SKILLS["reviewer"]], skillAvailabilityVerified=False,
                  boundary="Independent read-only review of the bound checkpoint against the original request. "
                           "Verify the evidence and report actual findings through core-review-record.")
    return result


def prepare(repo,document,store_hash,selection,*,graph,quality=None):
    fields(selection,(),('deliveryId','nextRequest','activityId'))
    ds=document['deliveries'];identifier=selection.get('deliveryId')
    active = active_deliveries(document)
    if 'deliveryId' in selection:
        d = next((d for d in ds if d['id'] == identifier), None)
        need(d is not None, 'Unknown continuation delivery.')
    else:
        d = active[0] if len(active) == 1 else None
    if 'activityId' in selection:
        need(set(selection) == {'deliveryId','activityId'} and d is not None and d['status']=='in_progress'
             and d.get('orchestrationActivation') and not is_deferred(document,d),
             'Choose a running Native activity in its active delivery.')
    action=None;template={};reason='';pending=False;g=None
    if d is not None:
        identifier=d['id'];template={'deliveryId':identifier};phase=d['status']
        recovery=None;readiness_stale=False
        if (phase in {'review','validation','acceptance'} and not is_deferred(document,d)
                and not (phase=='acceptance' and 'nextRequest' in selection)):
            g=graph(identifier)
            readiness_stale = any(a["status"] in {"stale", "failed"} for a in g["activities"])
            recovery = next((a for a in g["activities"] if a.get("canRepairProof")), None)
        own_cards = [s for s in document['stories'] if s.get('work', {}).get('deliveryId') == identifier]
        if own_cards and (phase == 'acceptance' or d not in active) and phase not in ('completed','cancelled'):
            reason = 'Use board and finish for the remaining Stories. Resume parked work with move.'
        elif recovery is not None:
            action = "repair-review"
            template = _repair_target(d, recovery)
            reason='Readiness has stale completed Reviewer proof on unchanged reviewed inputs. Publish its actual finalized handoff and apply exact repair; all unrelated proof, authority and resource fences remain.'
        elif readiness_stale:
            action='rework'
            reason='Readiness contains changed product or other unresolved work; preserve its history and use ordinary rework rather than a proof-only waiver.'
        elif is_deferred(document,d):
            action='execution-focus';need('nextRequest' in selection,'Deferred resumption needs the actual current request reference.')
            from pathlib import Path
            from .files import fingerprint
            try:
                current=all(fingerprint(Path(repo),ref['path'])==ref for ref in d.get('productBindings',[]))
            except (OSError,ValueError):
                current=False
            resume='resume' if current else 'resume_rework'
            c=focus_context(document,d,resume,selection['nextRequest'])
            template.update(action=resume,originalRequest=selection['nextRequest'],contextSha256=digest(c))
            reason=('Resume only through fresh readiness.' if current else
                    'The checkout changed. Use approvals --candidate-commit for the original revision or recheck-context for explicit acceptance based on a later recheck. Use resume_rework for requested changes only.')
        elif phase=='acceptance' and 'nextRequest' in selection:
            action='execution-focus';c=focus_context(document,d,'defer',selection['nextRequest'])
            template.update(action='defer',originalRequest=selection['nextRequest'],contextSha256=digest(c))
            reason='Preserve the pending owner decision while executing a genuinely separately authorized request.'
        elif phase=='planned':action='approve';reason='Apply the actual existing scoped plan authority.'
        elif phase=='in_progress' and d.get('executionPlan',{}).get('orchestration') and not d.get('orchestrationActivation'):
            action='orchestrate'
            template.update(action='activate',coordinatorSession=d['executionPlan']['orchestration']['coordinator']['session'])
            reason='Bind the actual approved coordinator and dispatchers with their capability evidence before dispatch; activation grants no new owner authority or allowance.'
        elif phase=='in_progress':
            g=graph(d['id'])
            if 'activityId' in selection:
                need(selection['activityId'] in g['runningIds'], 'Selected activity is not running.')
                selected = next(a for a in g['activities'] if a['id'] == selection['activityId'])
                action, template, reason = _running_action(d, selected)
            else:
                action, template, reason = _work_action(d, g)
        elif phase=='review':action='validate';reason='Consume the actual integrated independent review and current proof.'
        elif phase=='validation':action='acceptance';reason='Bind validation and all criterion evidence before asking the actual owner.'
        elif phase=='acceptance':action='accept';pending=True;reason='Record only the actual owner decision bound to this acceptance scope.'
        elif phase=='blocked':action='unblock';reason='Preserve the recorded blocker and apply its genuine resolution.'
        else:reason='Historical delivery; select current authorized work.'
    elif active:
        reason = ('Match the request to a Story and select its deliveryId, or plan a separate authorized Story. '
                  'Independent deliveries can continue together.')
    elif any('work' in s and s['status'] != 'done' for s in document['stories']):
        reason='Read board for the recorded handoff. Use move or finish on the named Stories.'
    else:
        action='plan' if any(s['status']=='ready' for s in document['stories']) else 'refine'
        reason='Prepare the next genuinely authorized outcome with its original request; no approval or allowance is inferred.'
    quality_assessment=None
    if quality is not None and d is not None and action in {'review','validate','acceptance'}:
        quality_assessment=quality(d)
        failures=[r for r in quality_assessment if r['state']!='passed']
        if failures:
            action=('rework' if d['status']!='in_progress' and 'qualityMeasurements' in d else 'measure')
            template={'deliveryId':d['id']}
            reason=('Recorded quality needs correction through ordinary rework; retain earlier evidence and resource history.' if action=='rework' else
                    'Record the missing current quality observations through the existing measurement operation before readiness; no new work attempt or owner exception is implied.')
    c=dict(version=1,storeSha256=store_hash,revision=document['revision'],selection=copy.deepcopy(selection),
        deliveryId=identifier,scopeSha256=d['scopeSha256'] if d else None,action=action,template=template,
        reason=reason,ownerDecisionPending=pending,originalRequest=_original_request(repo,d,g),
        pendingOwnerDeliveries=[dict(deliveryId=x['id'],acceptanceSha256=x.get('acceptanceSha256'),executionDeferred=is_deferred(document,x))
            for x in ds if x['status']=='acceptance'],deferredDeliveries=projection(document))
    if len(active) > 1:
        c['activeDeliveries'] = delivery_choices(active)
    if quality_assessment is not None:
        c['qualityAssessment']=quality_assessment
        c['qualityPlan']=copy.deepcopy(d.get('qualityPlan'))
        c['productBindings']=copy.deepcopy(d.get('productBindings',[]))
    if g is not None:
        c["assignment"] = _handoff(d, g, action, template)
    return dict(storeSha256=store_hash,context=c,contextSha256=digest(c),nextAction=dict(operation=action,requestTemplate=copy.deepcopy(template),reason=reason))


def resolve(repo,document,store_hash,request,*,graph,quality=None):
    replay(document,request)
    prepared=prepare(repo,document,store_hash,request.get('selection',{}),graph=graph,quality=quality)
    c=prepared['context'];need(request['contextSha256']==prepared['contextSha256'],'Continuation context changed; recover the current context before a new action.')
    need(c['action'] is not None,'Continuation is blocked by actual unfinished dependencies or decisions.')
    supplied=request['input'];template=c['template']
    need(all(k not in supplied or supplied[k]==v for k,v in template.items()),'Continuation input cannot replace its selected target, action or identity.')
    body={**copy.deepcopy(template),**copy.deepcopy(supplied)}
    record=dict(version=1,operationId=request['operationId'],requestSha256=digest(request),
        contextSha256=prepared['contextSha256'],action=c['action'],
        deliveryId=body.get('id') if c['action']=='plan' else c['deliveryId'],
        beforeRevision=document['revision'],afterRevision=document['revision']+1)
    return c['action'],body,record
