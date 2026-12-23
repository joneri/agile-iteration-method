# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/core_review.py
"""Independent usable-core review inside one writer attempt.

Snapshots are historical evidence. Only expansion checks current workspace bytes;
final activity completion and delivery proof still assess the current product.
Host identities/review truth remain supplied declarations, not authentication.
"""
from __future__ import annotations
import base64
import copy
import hashlib
import json
from .review import check_review
from .review_proof import digest, start_digest, requirements


def need(value,message):
    if not value: raise ValueError(message)


def fields(value,required,optional=()):
    need(isinstance(value,dict) and set(required)<=set(value)<=set(required)|set(optional),
         'Core operation has missing or unsupported fields.')


def writer(delivery,identifier,attempt):
    task=next((a for a in delivery.get('executionPlan',{}).get('activities',[]) if a['id']==identifier),None)
    receipt=next((r for r in reversed(delivery.get('activityReceipts',[])) if r['activityId']==identifier),None)
    need(task is not None and task['kind']=='write' and receipt is not None
         and type(attempt) is int and receipt['attempt']==attempt,'Core review requires the exact latest writer attempt.')
    return task,receipt


def checkpoints(delivery,receipt):
    return [c for c in delivery.get('coreCheckpoints',[]) if c['activityId']==receipt['activityId']
            and c['attempt']==receipt['attempt'] and c['startSha256']==start_digest(receipt)]


def reviews(delivery,checkpoint):
    return [r for r in delivery.get('coreReviews',[]) if r['checkpointSha256']==digest(checkpoint)]


def expansion(delivery,checkpoint):
    return next((e for e in delivery.get('coreExpansions',[]) if e['checkpointSha256']==digest(checkpoint)),None)


def stage(delivery,receipt):
    if not delivery.get('workflow',{}).get('coreReviewRequired'):return 'assigned_work'
    if receipt is None:return 'usable_core'
    cs=checkpoints(delivery,receipt)
    if not cs:return 'usable_core'
    c=cs[-1]
    if expansion(delivery,c):return 'expansion'
    rs=reviews(delivery,c)
    if not rs:return 'independent_core_review'
    return 'ready_to_expand' if rs[-1]['eligible'] else 'correct_core'


def snapshot_files(snapshot,bindings):
    need(isinstance(snapshot,dict) and snapshot.get('kind') in {'inline','git'},'Invalid historical core snapshot.')
    files=snapshot.get('files')
    need(isinstance(files,list) and len(files)==len(bindings),'Historical core snapshot coverage changed.')
    if snapshot['kind']=='git':
        need(files==bindings and isinstance(snapshot.get('commit'),str),'Historical Git core binding changed.')
        return None
    result={}
    for item,ref in zip(files,bindings):
        fields(item,('path','sha256','contentBase64'))
        need({k:item[k] for k in ('path','sha256')}==ref,'Historical core source binding changed.')
        try:payload=base64.b64decode(item['contentBase64'],validate=True)
        except (ValueError,TypeError) as exc:raise ValueError('Invalid historical source bytes.') from exc
        need(hashlib.sha256(payload).hexdigest()==ref['sha256'],'Historical core bytes changed.')
        result[ref['path']]=payload
    return result


def read_report(repo,delivery,checkpoint,reference,read_reference,*,require_eligible=False):
    payload=read_reference(reference)
    def pairs(items):
        result={}
        for k,v in items:
            need(k not in result,'Duplicate core review JSON key.');result[k]=v
        return result
    report=json.loads(payload,object_pairs_hook=pairs)
    need(reference['path']=='.aim/review-'+reference['sha256']+'.json','Core review needs an immutable published report.')
    need(report.get('coreCheckpointSha256')==digest(checkpoint)
         and report.get('scopeSha256')==delivery['scopeSha256']
         and report.get('sources')==checkpoint['sourceBindings']
         and report.get('originalRequirements')==requirements(delivery,repo=repo,stage="core"),
         'Core assessment does not retain its exact checkpoint and original request.')
    need(report.get('outcomeAssessment',{}).get('status') in {'met','gap','unproven'},'Core assessment must assess decisive original outcomes.')
    _,receipt=writer(delivery,checkpoint['activityId'],checkpoint['attempt'])
    tasks={a['id']:a for a in delivery['executionPlan']['activities']}
    authors={r['session'] for r in delivery.get('activityReceipts',[]) if tasks[r['activityId']]['kind']=='write' and r['at']<=checkpoint['at']}
    need(authors <= {i['session'] for i in report.get('implementers',[])},'Core review must disclose every recorded author.')
    # The checkpoint's retained bytes were validated independently; these are
    # historical source references, never freshness claims about today's files.
    checked=check_review(repo,report,[r['path'] for r in checkpoint['sourceBindings']],
        require_independent=True,read_reference=lambda root,ref:(None,ref in checkpoint['sourceBindings']))
    allowed={'Unresolved material finding: '+f for f in checked['unresolvedMaterialFindings']}
    if report['outcomeAssessment']['status']!='met':allowed.add('Original product outcome remains '+report['outcomeAssessment']['status'])
    need(not [d for d in checked['diagnostics'] if d not in allowed], 'Independent core review is invalid: '+'; '.join(checked['diagnostics']))
    if require_eligible:need(checked['eligible'],'Independent core has material gaps or missing decisive evidence; correct and re-review before expansion.')
    return report,checked['eligible']


def validate(delivery):
    cs=delivery.get('coreCheckpoints',[]);rs=delivery.get('coreReviews',[]);es=delivery.get('coreExpansions',[])
    by_digest={};tails={}
    for c in cs:
        fields(c,('version','activityId','attempt','startSha256','scopeSha256','sourceRequestSha256',
                  'sourceBindings','snapshot','evidence','previousCheckpointSha256','response','at'))
        _,receipt=writer_historical(delivery,c['activityId'],c['attempt'])
        need(type(c['version']) is int and c['version']==1 and c['startSha256']==start_digest(receipt)
             and c['scopeSha256']==delivery['scopeSha256']
             and c['sourceRequestSha256']==delivery.get('requestContext',{}).get('sourceRequest',{}).get('sha256'),
             'Core checkpoint start, scope or original request changed.')
        key=(c['activityId'],c['attempt']);previous=tails.get(key)
        need(c['previousCheckpointSha256']==(digest(previous) if previous else None),'Core correction history changed.')
        snapshot_files(c['snapshot'],c['sourceBindings'])
        need(bool(c['sourceBindings']) and bool(c['evidence']),'Core checkpoint lacks source or actual observation.')
        by_digest[digest(c)]=c;tails[key]=c
    seen=set()
    for r in rs:
        fields(r,('version','checkpointSha256','report','reviewerSession','eligible','at'))
        need(r['checkpointSha256'] in by_digest and r['checkpointSha256'] not in seen
             and type(r['version']) is int and r['version']==1 and type(r['eligible']) is bool,
             'Invalid or duplicate core review.')
        seen.add(r['checkpointSha256'])
    seen=set()
    for e in es:
        fields(e,('version','checkpointSha256','reviewSha256','startSha256','at'))
        c=by_digest.get(e['checkpointSha256'])
        need(c is not None and e['checkpointSha256'] not in seen and e['startSha256']==c['startSha256']
             and type(e['version']) is int and e['version']==1,'Invalid core expansion event.')
        review=next((r for r in rs if r['checkpointSha256']==e['checkpointSha256']),None)
        need(review is not None and review['eligible'] and digest(review)==e['reviewSha256'],
             'Expansion lacks the actual passed independent review.')
        seen.add(e['checkpointSha256'])


def writer_historical(delivery,identifier,attempt):
    # Old attempts stay verifiable after normal rework and new attempts.
    task=next((a for a in delivery.get('executionPlan',{}).get('activities',[]) if a['id']==identifier),None)
    receipt=next((r for r in delivery.get('activityReceipts',[]) if r['activityId']==identifier and r['attempt']==attempt),None)
    need(task is not None and task['kind']=='write' and receipt is not None,'Missing historical core writer.')
    return task,receipt


def verify(repo,delivery,*,bind,read_reference,verify_git):
    validate(delivery)
    for c in delivery.get('coreCheckpoints',[]):
        if c['snapshot']['kind']=='git':verify_git(c['sourceBindings'],c['snapshot']['commit'])
        for ref in c['evidence']:bind(ref)
    for event in delivery.get('coreReviews',[]):
        c=next(c for c in delivery['coreCheckpoints'] if digest(c)==event['checkpointSha256'])
        # read_report uses latest writer identity; history is read with only the
        # matching historical attempt exposed, preserving all author sessions.
        view=copy.deepcopy(delivery)
        view['activityReceipts']=[r for r in view['activityReceipts'] if r['activityId']!=c['activityId'] or r['attempt']<=c['attempt']]
        ref=bind(event['report']);report,eligible=read_report(repo,view,c,ref,read_reference)
        need(eligible==event['eligible'] and report['reviewer']['session']==event['reviewerSession'],
             'Recorded core assessment changed.')


def change(repo,delivery,command,request,*,bind_sources,bind_evidence,read_reference,retain_sources,check_reference,at):
    common=('deliveryId','activityId','attempt')
    need(delivery['status']=='in_progress' and delivery.get('workflow',{}).get('coreReviewRequired'),
         'Core staging requires an approved current material workflow.')
    task,receipt=writer(delivery,request.get('activityId'),request.get('attempt'))
    need(receipt['status']=='running' and receipt.get('reworkRevision',0)==delivery.get('activityReworkRevision',0),
         'Core staging requires the actual running writer generation.')
    cs=checkpoints(delivery,receipt);previous=cs[-1] if cs else None
    if command=='core-checkpoint':
        fields(request,common+('sourcePaths','evidence'),('response','sourceCommit'))
        need(previous is None or (not expansion(delivery,previous) and reviews(delivery,previous)),
             'Review the current core before replacing it; expanded work needs normal rework.')
        response=request.get('response')
        need((previous is None and response is None) or (isinstance(response,str) and 0<len(response.strip())<=2000),
             'A corrected core must retain a bounded response to its prior review.')
        from .graph import _source_scope
        _source_scope(task,request['sourcePaths'])
        bindings=bind_sources(request['sourcePaths']);proof=bind_evidence(request['evidence'])
        from .behavior import require_writer
        require_writer(repo, delivery, task['id'], bindings, proof)
        c=dict(version=1,activityId=task['id'],attempt=receipt['attempt'],startSha256=start_digest(receipt),
            scopeSha256=delivery['scopeSha256'],sourceRequestSha256=delivery['requestContext']['sourceRequest']['sha256'],
            sourceBindings=bindings,snapshot=retain_sources(bindings,request.get('sourceCommit')),evidence=proof,
            previousCheckpointSha256=digest(previous) if previous else None,response=response,at=at)
        delivery.setdefault('coreCheckpoints',[]).append(c);return c
    need(previous is not None,'Publish a usable core before review or expansion.')
    if command=='core-review':
        fields(request,common+('checkpointSha256','report'))
        need(request['checkpointSha256']==digest(previous) and not reviews(delivery,previous),
             'Core review names a stale or already assessed checkpoint.')
        ref=bind_evidence([request['report']])[0]
        report,eligible=read_report(repo,delivery,previous,ref,read_reference)
        r=dict(version=1,checkpointSha256=digest(previous),report=ref,reviewerSession=report['reviewer']['session'],eligible=eligible,at=at)
        delivery.setdefault('coreReviews',[]).append(r);return r
    fields(request,common+('checkpointSha256',))
    need(command=='expand-core' and request['checkpointSha256']==digest(previous) and not expansion(delivery,previous),
         'Expansion names a stale or already expanded checkpoint.')
    rs=reviews(delivery,previous)
    need(bool(rs) and rs[-1]['eligible'],'Independent core review has unresolved gaps; correct and re-review.')
    for ref in previous['sourceBindings']:check_reference(ref)
    read_report(repo,delivery,previous,rs[-1]['report'],read_reference,require_eligible=True)
    event=dict(version=1,checkpointSha256=digest(previous),reviewSha256=digest(rs[-1]),startSha256=start_digest(receipt),at=at)
    delivery.setdefault('coreExpansions',[]).append(event);return event


def format_report(repo,delivery,request):
    fields(request,('deliveryId','activityId','attempt','checkpointSha256','implementers','reviewer','findings','outcomeAssessment'),('notes','observations'))
    _,receipt=writer(delivery,request['activityId'],request['attempt'])
    cs=checkpoints(delivery,receipt)
    need(bool(cs) and digest(cs[-1])==request['checkpointSha256'],'Assessment names a stale core checkpoint.')
    c=cs[-1]
    report=dict(version=1,scopeSha256=delivery['scopeSha256'],coreCheckpointSha256=digest(c),
        sources=copy.deepcopy(c['sourceBindings']),originalRequirements=requirements(delivery,repo=repo,stage="core"),
        implementers=copy.deepcopy(request['implementers']),reviewer=copy.deepcopy(request['reviewer']),
        findings=copy.deepcopy(request['findings']),outcomeAssessment=copy.deepcopy(request['outcomeAssessment']),reviewMode='independent')
    for key in ('notes','observations'):
        if key in request:report[key]=copy.deepcopy(request[key])
    payload=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode()
    sha=hashlib.sha256(payload).hexdigest()
    reference=dict(path='.aim/review-'+sha+'.json',sha256=sha)
    read_report(repo,delivery,c,reference,lambda ref:payload)
    return report
