"""Repeatable CLI traffic comparison. No live agents, authorization or billing."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
CLI = Path('skills/agile-iteration-method/scripts')
DI = 'DI-ORDER'
GOAL = 'Reopen a receipt with the correct discounted total in cents.'
STORY = 'US-FARE'
PATH = 'fare.py'
SOURCE = """import json, sys
from pathlib import Path
receipt = Path('receipt.json')
if len(sys.argv) > 1:
    receipt.write_text(json.dumps({'total':(int(sys.argv[1])+1)//2}))
print(json.loads(receipt.read_text())['total'])
"""


def digest(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def compare(repo, bundle, candidate, *, exercise=False):
    """Keep optional fault injection out of the original traffic comparison."""
    extra = {}
    prices = [1, 2, 3, 4, 5, 199, 200, 248, 249, 399]
    calls = []
    token = None

    def run(tool, name, payload, *flags, reject=False):
        nonlocal token
        args = [sys.executable, str(bundle/tool), name, '--repo',str(repo), *flags]
        if token and '--check' not in flags:
            args.extend(['--expected-sha256',token])
        raw = json.dumps(payload).encode()
        r = subprocess.run(args, cwd=repo, input=raw, capture_output=True, timeout=20)
        if reject:
            assert r.returncode == 2, r.stdout
            assert hashlib.sha256((repo/'.aim/product-backlog.json').read_bytes()).hexdigest() == token
            calls.append((name+'-rejected',len(raw),len(r.stderr)))
            return json.loads(r.stderr)
        if r.returncode:
            raise ValueError(name+' '+r.stderr.decode())
        calls.append((name,len(raw),len(r.stdout)))
        reply = json.loads(r.stdout)
        token = reply.get('storeSha256',token)
        return reply

    def story(name, data, receipt=True):
        flag = '--delta' if candidate else '--receipt'
        response = run('aim_stories.py', name, data, *([flag] if receipt else []))
        if name == 'acceptance':
            assert response.get('deliveryQuestion')
        return response

    def delivery():
        return json.loads((repo/'.aim/product-backlog.json').read_bytes())['deliveries'][0]

    def evidence(name, data):
        path = '.aim/'+name
        payload = json.dumps(data).encode()
        (repo/path).write_bytes(payload)
        return dict(path=path,sha256=hashlib.sha256(payload).hexdigest())

    (repo/'.aim').mkdir()
    criteria = [dict(id='AC-1',text=GOAL)]
    catalog = dict(intents=[dict(id='INT-ORDER',statement=GOAL)],
        epics=[dict(id='EPIC-SALE',intentId='INT-ORDER',title='Sale',outcome=GOAL,acceptanceCriteria=criteria)],
        stories=[dict(id=STORY,epicId='EPIC-SALE',title='Receipt',persona='Buyer',need=GOAL,
                      benefit='Check a charge',priority=1,status='ready',acceptanceCriteria=criteria)])
    source = dict(version=1,references=[],nonGoals=[],
                  request=dict(kind='user',threadId='fixture',messageId='order',text=GOAL),
                  decisiveOutcomes=[dict(id='OUT-ORDER',text=GOAL)])
    capability = dict(id='aim-native-orchestrator',version='4.9.0')
    inspect = dict(outcomes=[dict(id='INT-ORDER',requirement=GOAL,paths=[PATH])],
                   policy=dict(delegationAllowed=True,maxWorkers=1,checkpointAttemptBudget=3),
                   coordinator=dict(session='lead',capability=capability,permittedDecisions=['continue_bounded']),
                   stories=[dict(id=STORY,outcomeId='INT-ORDER',paths=[PATH])])
    check = dict(id='QC-SAVE',criteria=[STORY+'/AC-1'],kind='journey',stage='both',
                 workload='odd and even',environment='CLI',method='Reopen saved receipt',
                 expected={'correct':2},goalIds=[])
    quality = dict(checks=[check],numericGoals='not_applicable',reviewPolicy=dict(mode='independent'),
        primaryResult=dict(checkId='QC-SAVE',notApplicableReason='Exact totals only.'),
        caseCoverage=dict(failureCases=dict(checkIds=['QC-SAVE']),resultValidity=dict(checkIds=['QC-SAVE']),
                          nonDefaultModes=dict(notApplicableReason='One mode.'),
                          workloadFamilies=dict(notApplicableReason='One functional flow.')),
        rationale='Check persisted rounding on adjacent prices.',
        sharedRequirements=[dict(source='INT-ORDER',requirement=GOAL,checkIds=['QC-SAVE'])])
    plan = dict(id=DI,title='Receipt',goal=GOAL,planEvidence=[evidence('plan',GOAL)],qualityPlan=quality)
    mapping = {'OUT-ORDER':check['criteria']}
    options = {}
    if exercise:
        labels = ['Save and reopen '+str(p) for p in prices]
        inspect['stories'][0].update(behaviorCases=labels, together=[labels[i:i+2] for i in range(0,10,2)])
        options['modelPool'] = dict(version=1, budget=dict(maxStarts=2), choices=[
            dict(id='dev',model='gpt-6-luna',reasoningEffort='high'),
            dict(id='review',model='fixture-reviewer',reasoningEffort='high')])
        choice = dict(choiceId='dev',task=GOAL,risk='Check adjacent cents',budgetReason='Leave a final review')
        selections = evidence('selection.json',[dict(deliveryId=DI,activityId='implement',modelSelection=choice)])
        sent = run('aim_orchestrate.py','handoff',source)
        args = sent['resumeArgs']
        assert args[:3] == ['handoff','--repo','.']
        received = run('aim_orchestrate.py', args[0], None, *args[3:])
        assert received['source']==source and not received['authorityGranted']
        source = received['sourceRequest']
    if candidate:
        run('aim_orchestrate.py','stage',dict(delivery=plan,catalog=catalog,boundaries=inspect,
                                               source=source,outcomeCriteria=mapping,**options))
    else:
        story('import',catalog)
        ref = story('request-record',source,False)
        graph = run('aim_orchestrate.py','plan',inspect)
        story('plan',dict(plan,storyIds=[STORY],executionPlan=graph,
                          requestContext=dict(sourceRequest=ref,outcomeCriteria=mapping)))
    assert delivery()['status']=='planned'
    scope = delivery()['scopeSha256']
    story('approve',dict(deliveryId=DI,authority=dict(kind='user',scopeSha256=scope,
                         **evidence('approval','Synthetic plan authority for the fixture only.'))))
    activation = [evidence('activate','Fixture coordinator')]
    story('orchestrate',dict(deliveryId=DI,action='activate',coordinatorSession='lead',
          dispatchers=[dict(session='lead',capability=capability,evidence=activation)],evidence=activation))
    if exercise:
        brief = run('aim_orchestrate.py','handoff',None,'--delivery-id',DI)
        args = brief['resumeArgs']
        assert args[:3] == ['pulse','--repo','.']
        extra['resumeArgsBytes'] = len(json.dumps(args).encode())
        extra['ledgerBytes'] = (repo/'.aim/product-backlog.json').stat().st_size
        wave = run('aim_orchestrate.py',args[0],None,*args[3:],'--slots','1','--input',selections['path'])
        assert wave['brief']['scopeSha256']==scope and wave['brief']['coordinatorSession']=='lead'
    else:
        wave = run('aim_orchestrate.py','pulse' if candidate else 'schedule',None,'--slots','1','--delivery-id',DI)
    assert wave['ready'][0]['activityId']=='implement'
    writer = dict(deliveryId=DI,activityId='implement',attempt=1)
    target = dict(writer,session='writer',scopeSha256=scope,coordinatorSession='lead')

    def event(kind, data, **options):
        return run('aim_orchestrate.py','event',dict(target,event=kind,data=data,operationId=kind),**options)

    start = dict(deliveryId=DI,activityId='implement',status='running',
                 coordinatorSession='lead',session='writer',actionKey='build')
    if exercise:
        start['modelSelection'] = choice
    dispatch = story('dispatch-check',start,False)
    if candidate:
        launch = event('start',dict(actionKey='build',**({'modelSelection':choice} if exercise else {})))
        if exercise:
            packets = launch['workPackages']
            assert packets == dispatch['workPackages'] == wave['ready'][0]['workPackages']
            assert launch['launchSettings']['model']=='gpt-6-luna' and packets['sameWriter']
            assert packets['basis']=='provisional_model_default'
            assert len(packets['steps'])==5
            resumed = run('aim_orchestrate.py','pulse',None,'--delivery-id',DI,'--slots','0')
            assert resumed['running'][0]['workPackages']==packets
            assert resumed['deliveries'][0]['childAllowance']['remainingStarts']==1
            extra.update(packageSizes=list(map(len,packets['steps'])),writerStarts=1)
    else:
        story('activity',start)
    setup = len(calls)

    def check_receipt(price, expected):
        def app(*args):
            return int(subprocess.check_output([sys.executable,repo.resolve()/PATH,*args],cwd=store,timeout=10))
        with tempfile.TemporaryDirectory() as store:
            assert app(str(price)) == expected
            assert json.loads((Path(store)/'receipt.json').read_text()) == {'total':expected}
            assert app() == expected

    (repo/PATH).write_text(SOURCE)
    check_receipt(249,125)
    check_receipt(248,124)
    observed = dict(method=check['method'],observed='249 → 125 and 248 → 124 in a new process')
    proof = evidence('check',observed)
    if candidate:
        core = dict(sourcePaths=[PATH],selfCheck=observed)
        if exercise:
            ids = wave['ready'][0]['behaviorCases']
            assert len(ids)==len(prices)
            amounts = dict(zip(ids, prices))
            def probe(group):
                cases = [dict(id=k,expected=(amounts[k]+1)//2,method='Read in a second process')
                         for k in group]
                cmd = [sys.executable,'-B',str(Path(__file__).with_name('observe.py').resolve()),
                       json.dumps({k:amounts[k] for k in group})]
                return run('aim_orchestrate.py','probe',dict(sourcePaths=[PATH],cases=cases),'--check',*cmd)

            steps = packets['steps']
            assert [case for group in steps for case in group] == ids
            # Same totals at 248/249. Only the first packet exercises a one-cent order.
            (repo/PATH).write_text(SOURCE.replace('int(sys.argv[1])+1', 'int(sys.argv[1])+int(sys.argv[1]!="1")'))
            check_receipt(249,125)
            check_receipt(248,124)
            red = probe(steps[0])
            assert red['failed']==[ids[0]]
            extra['failureInFirstPackage'] = red['failed']
            (repo/PATH).write_text(SOURCE)
            def checked(group):
                measured = probe(group)
                assert not measured['failed']
                return measured['evidence']
            core['evidence'] = [checked(group) for group in steps[:3]]
            gap = event('core',core,reject=True)
            assert gap['target']['session']=='writer' and gap['nextAction']=='return_to_writer'
            assert [x['id'] for x in gap['coverage']['missing']]==ids[6:]
            assert not delivery().get('coreCheckpoints') and len(delivery()['activityReceipts'])==1
            extra.update(returned=len(gap['coverage']['missing']),reviewBeforeCorrection=False)
            core['evidence'].extend(checked(group) for group in steps[3:])
            coverage = run('aim_orchestrate.py','coverage',dict(deliveryId=DI,activityId='implement',
                           evidence=[red['evidence'],*core['evidence']],regressions={ids[0]:red['sources']},
                           sourcePaths=[PATH]))
            assert coverage['verified'] and coverage['passed']==10
            extra['verifiedCases'] = coverage['passed']
        checkpoint = event('core',core)['checkpointSha256']
    else:
        story('core-checkpoint',dict(writer,sourcePaths=[PATH],evidence=[proof]))
        checkpoint = digest(delivery()['coreCheckpoints'][-1])
    # The two runs use the same synthetic reviewer identities and checks.
    check_receipt(1,1)
    check_receipt(2,1)
    actors = dict(implementers=[dict(id='writer',session='writer')],reviewer=dict(id='peer',session='peer'),
                  findings=[],outcomeAssessment=dict(status='met',summary='Reopened both saved totals.'))
    finish = dict(sourcePaths=[PATH],evidence=[proof])
    if candidate:
        event('verdict',dict(actors,checkpointSha256=checkpoint))
        event('done',finish)
    else:
        version = dict(writer,checkpointSha256=checkpoint)
        report = story('core-review-record',dict(version,**actors),False)
        story('core-review',dict(version,report=report))
        story('expand-core',version)
        story('activity',dict(writer,status='completed',session='writer',**finish))
    assert len(delivery()['coreExpansions'])==1
    bindings = delivery()['activityReceipts'][0]['sourceBindings']
    actual = {key:check[key] for key in ('workload','method','environment')}
    actual.update(checkId='QC-SAVE',observed={'correct':2},productBindingsSha256=digest(bindings))
    report = dict(qualityMeasurementVersion='1.0',measurements=[],qualityCheckVersion='1.0',checks=[actual])
    story('measure',dict(deliveryId=DI,bindings=bindings,qualityMeasurements=[evidence('measured.json',report)]))
    final = dict(deliveryId=DI,activityId='integrate-review')
    review_start = dict(final,session='peer',status='running',coordinatorSession='lead',actionKey='inspect')
    if exercise:
        review_start['modelSelection'] = dict(choice,choiceId='review')
    review_dispatch = story('dispatch-check',review_start,False)
    assert 'workPackages' not in review_dispatch
    story('activity',review_start)
    check_receipt(399,200)
    handoff = story('review-handoff',dict(final,attempt=1,finalized=True,sourcePaths=[PATH],
                                          reviewMode='independent',**actors),False)
    story('activity',dict(final,attempt=1,status='completed',session='peer',sourcePaths=[PATH],evidence=[handoff]))
    story('review',dict(deliveryId=DI,sourcePaths=[PATH]))
    story('validate',dict(deliveryId=DI,evidence=[handoff]))
    story('acceptance',dict(deliveryId=DI,evidence=[proof],
          criteria=[dict(storyId=STORY,criterionId='AC-1',evidence=[proof])]))
    assert delivery()['status']=='acceptance'
    return dict(**extra, setupCalls=setup, calls=len(calls), jsonInBytes=sum(c[1] for c in calls),
                stdoutBytes=sum(c[2] for c in calls), steps=[c[0] for c in calls], status=delivery()['status'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path, help='Unmodified source root for v5.3.0')
    parser.add_argument('--package',type=Path,help='Extracted candidate skill directory')
    parser.add_argument('--exercise',action='store_true',help='Also reject a partial handoff and recover')
    args = parser.parse_args()
    for label, root in [('baseline',args.baseline.resolve()),('candidate',ROOT)]:
        with tempfile.TemporaryDirectory() as folder:
            bundle = args.package.resolve()/'scripts' if label=='candidate' and args.package else root/CLI
            print(label, json.dumps(compare(Path(folder),bundle,label=='candidate')))
    if args.exercise:
        with tempfile.TemporaryDirectory() as folder:
            print('exercise', json.dumps(compare(Path(folder),bundle,True,exercise=True)))
