"""Core review order, historical baselines and idempotent public continuation."""
import copy
import hashlib
import json
import subprocess
import sys
import unittest
import test_aim_stories as fixture
import test_aim_current_workflow as current
import aim_stories as s
from aim_quality.core_review import format_report
from aim_quality.continuation import prepare

class CoreContinuationTests(unittest.TestCase):
    setUp=fixture.StoryDeliveryTests.setUp
    artifact=fixture.StoryDeliveryTests.artifact
    mutate=fixture.StoryDeliveryTests.mutate
    authority=fixture.StoryDeliveryTests.authority
    current_plan=current.CurrentWorkflowTests.current_plan

    def active(self):
        self.current_plan();d=self.document['deliveries'][0]
        self.mutate('approve',dict(deliveryId='DI-1',authority=self.authority(d['scopeSha256'])))
        self.mutate('orchestrate',dict(deliveryId='DI-1',action='activate',coordinatorSession='coordinator',
            dispatchers=[dict(session='coordinator',capability=dict(id='aim-native-orchestrator',version='4.9.0'),evidence=[self.evidence])],evidence=[self.evidence]))
        self.mutate('activity',dict(deliveryId='DI-1',activityId='implement',status='running',session='actual-author',coordinatorSession='coordinator',actionKey='core'))

    def next(self):
        return prepare(self.repo,self.document,self.token,{},graph=lambda identifier:s.project_graph(self.repo,self.document,self.token,identifier))

    def go(self,identity,body):
        c=self.next();request=dict(operationId=identity,contextSha256=c['contextSha256'],input=body)
        result=self.mutate('continue',request)
        return request,result

    def checkpoint(self,response=None):
        body=dict(sourcePaths=['app.py'],evidence=[self.evidence])
        if response:body['response']=response
        self.go('core-'+str(self.document['revision']),body)
        return self.document['deliveries'][0]['coreCheckpoints'][-1]

    def review(self,*,negative=False,reviewer='independent-reviewer'):
        d=self.document['deliveries'][0];c=d['coreCheckpoints'][-1]
        report=format_report(self.repo,d,dict(deliveryId='DI-1',activityId='implement',attempt=1,checkpointSha256=s.digest(c),
            implementers=[dict(id='author',session='actual-author')],reviewer=dict(id='reviewer',session=reviewer),
            findings=[dict(id='F-OMITTED',severity='material',status='open',description='Core cannot recover the order.')] if negative else [],
            outcomeAssessment=dict(status='gap' if negative else 'met',summary='Independent actual core behavior assessment.')))
        ref=s.save_review_record(self.repo,report)
        return self.go('review-'+str(self.document['revision']),dict(report=ref))

    def reject(self,command,body,pattern):
        before=(self.repo/s.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,pattern):s.execute(self.repo,command,body,self.token)
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)

    def test_completion_cannot_substitute_late_review_for_early_sequence(self):
        self.active()
        assignment=self.next()['context']['assignment']
        self.assertEqual(assignment['stage'],'usable_core')
        self.assertIn('Recover the order',assignment['originalRequest']['request']['text'])
        self.reject('activity',dict(deliveryId='DI-1',activityId='implement',status='completed',session='actual-author',attempt=1,sourcePaths=['app.py'],evidence=[self.evidence]),'usable-core')
        c=self.checkpoint()
        self.reject('expand-core',dict(deliveryId='DI-1',activityId='implement',attempt=1,checkpointSha256=s.digest(c)),'review')
        self.review(negative=True)
        self.assertEqual(self.next()['nextAction']['operation'],'core-checkpoint')
        self.reject('expand-core',dict(deliveryId='DI-1',activityId='implement',attempt=1,checkpointSha256=s.digest(c)),'unresolved')

    def test_corrected_core_expands_same_attempt_and_remains_historical(self):
        self.active();self.checkpoint();self.review(negative=True)
        (self.repo/'app.py').write_text('Corrected recovery behavior.\n')
        self.checkpoint('Restored the original missing recovery behavior.');self.review()
        before=copy.deepcopy(self.document['deliveries'][0]['activityReceipts'])
        resources=copy.deepcopy(self.document['orchestration'])
        self.go('expand',{})
        self.assertEqual(before,self.document['deliveries'][0]['activityReceipts'])
        self.assertEqual(resources,self.document['orchestration'])
        (self.repo/'app.py').write_text('Legitimate expanded product with retained corrected recovery.\n')
        self.go('complete',dict(sourcePaths=['app.py'],evidence=[self.evidence]))
        s.load(self.repo)
        self.assertEqual(len(self.document['deliveries'][0]['activityReceipts']),1)
        self.assertEqual(len(self.document['deliveries'][0]['coreReviews']),2)
        self.assertEqual(self.document['deliveries'][0]['activityReceipts'][0]['attempt'],1)

    def test_source_race_after_passed_review_blocks_expansion_atomically(self):
        self.active();c=self.checkpoint();self.review()
        (self.repo/'app.py').write_text('Different from the independently assessed core.')
        self.reject('expand-core',dict(deliveryId='DI-1',activityId='implement',attempt=1,checkpointSha256=s.digest(c)),'Evidence changed')

    def test_same_operation_retry_with_old_cas_returns_confirmed_receipt(self):
        self.active();old_token=self.token
        request,result=self.go('unknown-dispatch-outcome',dict(sourcePaths=['app.py'],evidence=[self.evidence]))
        before=(self.repo/s.FILE).read_bytes()
        retry=s.execute(self.repo,'continue',request,old_token)
        self.assertTrue(retry['idempotent']);self.assertEqual((self.repo/s.FILE).read_bytes(),before)
        changed={**request,'input':{**request['input'],'response':'Different content'}}
        self.reject('continue',changed,'different input')

    def test_stale_context_cannot_select_new_activity_or_invent_authority(self):
        self.active();c=self.next();self.checkpoint()
        self.reject('continue',dict(operationId='old-context',contextSha256=c['contextSha256'],input={}), 'context changed')
        c=self.next()
        self.reject('continue',dict(operationId='wrong-target',contextSha256=c['contextSha256'],input={'activityId':'integrate-review'}),'cannot replace')

    def test_self_review_does_not_unlock_expansion(self):
        self.active();self.checkpoint()
        with self.assertRaisesRegex(ValueError,'independent|Independent'):self.review(reviewer='actual-author')

    def test_actual_cli_recovery_reaches_second_effective_proof_correction(self):
        import test_aim_early_proof as early
        c=early.EarlyReviewProofTests();c.setUp();self.addCleanup(c.doCleanups);c.incident();c.repair()
        original=copy.deepcopy(c.document['deliveries'][0]['activityReceipts']);resources=copy.deepcopy(c.document['orchestration'])
        (c.repo/c.request['handoff']['path']).write_text('Effective immutable proof was externally corrupted.')
        replacement=c.handoff(notes='Truthful second finalized publication; unchanged actual reviewed product.')
        p=subprocess.run([sys.executable,str(fixture.ROOT/'scripts/aim_stories.py'),'--repo',str(c.repo),'continuation-context'],input='{}',text=True,capture_output=True)
        self.assertEqual(p.returncode,0,p.stderr)
        context=json.loads(p.stdout);self.assertEqual(context['nextAction']['operation'],'repair-review')
        result=s.execute(c.repo,'continue',dict(operationId='second-proof-recovery',contextSha256=context['contextSha256'],
            input=dict(handoff=replacement,reason='Preserve the externally damaged effective proof anomaly without new work.')),c.token)
        self.assertEqual(result['document']['deliveries'][0]['activityReceipts'],original)
        self.assertEqual(result['document']['orchestration'],resources)
        self.assertEqual(len(result['document']['deliveries'][0]['reviewProofCorrections']),2)

    def test_actual_cli_context_is_read_only_and_contains_original_request(self):
        self.active();before=(self.repo/s.FILE).read_bytes()
        p=subprocess.run([sys.executable,str(fixture.ROOT/'scripts/aim_stories.py'),'--repo',str(self.repo),'continuation-context'],input='{}',text=True,capture_output=True)
        self.assertEqual(p.returncode,0,p.stderr)
        c=json.loads(p.stdout);self.assertEqual(c['nextAction']['operation'],'core-checkpoint')
        self.assertIn('Recover the order',c['context']['originalRequest']['request']['text'])
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)
