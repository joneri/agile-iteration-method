# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/continuation.py
"""One state-derived continuation action, with exact request retry identity.

This selects supported operations; it never launches agents, supplies an owner
answer, expands resources or proves semantic independence of new work.
"""
from __future__ import annotations
import copy
import re
from .deferral import execution_active, is_deferred, context as focus_context, projection
from .review_proof import digest, is_review_task
from .source_request import read_context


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


def prepare(repo,document,store_hash,selection,*,graph,quality=None):
    fields(selection,(),('deliveryId','nextRequest'))
    ds=document['deliveries'];identifier=selection.get('deliveryId')
    d=next((d for d in ds if d['id']==identifier),None) if identifier else next((d for d in ds if execution_active(document,d)),None)
    need(not identifier or d is not None,'Unknown continuation delivery.')
    action=None;template={};reason='';pending=False;g=None
    if d is not None:
        identifier=d['id'];template={'deliveryId':identifier};phase=d['status']
        recovery=None;readiness_stale=False
        if (phase in {'review','validation','acceptance'} and not is_deferred(document,d)
                and not (phase=='acceptance' and 'nextRequest' in selection)):
            from pathlib import Path
            from .files import fingerprint
            g=graph(identifier);nodes={a['id']:a for a in g['activities']}
            receipts={r['activityId']:r for r in d.get('activityReceipts',[])}
            readiness_stale=any(a['status'] in {'stale','failed'} for a in g['activities'])
            for a in g['activities']:
                r=receipts.get(a['id'])
                if a['status']!='stale' or not is_review_task(a) or not r or r['status']!='completed':continue
                if r.get('reworkRevision',0)!=d.get('activityReworkRevision',0):continue
                if not all(nodes[dep]['status']=='completed' for dep in a['dependsOn']):continue
                try:current=all(fingerprint(Path(repo),ref['path'])==ref for ref in a['sourceBindings'])
                except (OSError,ValueError):current=False
                if current:recovery=(a,r);break
        if recovery is not None:
            a,r=recovery;action='repair-review'
            template.update(activityId=a['id'],attempt=r['attempt'],receiptSha256=digest(r),
                coordinatorSession=d.get('orchestrationActivation',{}).get('coordinatorSession'))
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
                    'The historical product differs from the current workspace; resume atomically into rework, preserving the pending decision and resource history.')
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
            running=[a for a in g['activities'] if a['status']=='running']
            stale=[a for a in g['activities'] if a['status']=='stale']
            ready=[a for a in g['activities'] if a['status']=='ready']
            a=(running or stale or ready or [None])[0] if g.get('configured') else None
            if a:
                template.update(activityId=a['id'])
                receipt=next((r for r in reversed(d.get('activityReceipts',[])) if r['activityId']==a['id']),None)
                if a['status']=='running':
                    from .core_review import stage, checkpoints
                    s=stage(d,receipt) if a['kind']=='write' else 'assigned_work'
                    template['attempt']=receipt['attempt']
                    if s in {'usable_core','correct_core'}:
                        action='core-checkpoint';reason='Publish the usable core and actual observations, with a response to any prior gap.'
                    elif s=='independent_core_review':
                        action='core-review';template['checkpointSha256']=digest(checkpoints(d,receipt)[-1])
                        reason='The separate continuing Reviewer assesses this immutable core against the original request.'
                    elif s=='ready_to_expand':
                        action='expand-core';template['checkpointSha256']=digest(checkpoints(d,receipt)[-1])
                        reason='Passed independent core review permits expansion in this same writer attempt.'
                    else:
                        action='activity';template.update(status='completed',session=receipt['session'])
                        reason='Complete the actual running assignment with current product and proof.'
                elif a['status']=='stale' and is_review_task(a) and receipt and receipt['status']=='completed':
                    action='repair-review';template.update(attempt=receipt['attempt'],receiptSha256=digest(receipt),
                        coordinatorSession=d.get('orchestrationActivation',{}).get('coordinatorSession'))
                    reason='If only proof changed, publish its actual finalized handoff and repair it; ordinary recovery gates still check product, prerequisites and all unrelated work.'
                else:
                    action='activity';template.update(status='running')
                    if 'orchestrationActivation' in d:template['coordinatorSession']=d['orchestrationActivation']['coordinatorSession']
                    reason='Dispatch-check and record this exact assignment before actual host work; retain all campaign limits.'
            elif g['activities'] and all(a['status']=='completed' for a in g['activities']):
                action='review';reason='Enter integrated review with current product bindings and independent core evidence.'
            elif not g.get('configured'):
                action='review';reason='Legacy workflow: preserve its original contract; early workflow control is unassessed.'
            else:
                reason='Resolve the actual dependency or campaign blocker; no owner answer or resource renewal is inferred.'
        elif phase=='review':action='validate';reason='Consume the actual integrated independent review and current proof.'
        elif phase=='validation':action='acceptance';reason='Bind validation and all criterion evidence before asking the actual owner.'
        elif phase=='acceptance':action='accept';pending=True;reason='Record only the actual owner decision bound to this acceptance scope.'
        elif phase=='blocked':action='unblock';reason='Preserve the recorded blocker and apply its genuine resolution.'
        else:reason='Historical delivery; select current authorized work.'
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
        reason=reason,ownerDecisionPending=pending,originalRequest=read_context(repo,d) if d else None,
        pendingOwnerDeliveries=[dict(deliveryId=x['id'],acceptanceSha256=x.get('acceptanceSha256'),executionDeferred=is_deferred(document,x))
            for x in ds if x['status']=='acceptance'],deferredDeliveries=projection(document))
    if quality_assessment is not None:
        c['qualityAssessment']=quality_assessment
        c['qualityPlan']=copy.deepcopy(d.get('qualityPlan'))
        c['productBindings']=copy.deepcopy(d.get('productBindings',[]))
    if g is not None:c['assignment']=next((a['assignment'] for a in g['activities'] if a['id']==template.get('activityId')),None)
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
        contextSha256=prepared['contextSha256'],action=c['action'],deliveryId=c['deliveryId'],
        beforeRevision=document['revision'],afterRevision=document['revision']+1)
    return c['action'],body,record
