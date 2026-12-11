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

    def active(self, measured=True):
        self.current_plan();d=self.document['deliveries'][0]
        request=dict(deliveryId='DI-1',authority=self.authority(d['scopeSha256']))
        if measured:self.mutate('approve',request)
        else:
            r=s.execute(self.repo,'approve',request,self.token);self.document=r['document'];self.token=r['storeSha256']
        self.mutate('orchestrate',dict(deliveryId='DI-1',action='activate',coordinatorSession='coordinator',
            dispatchers=[dict(session='coordinator',capability=dict(id='aim-native-orchestrator',version='4.9.0'),evidence=[self.evidence])],evidence=[self.evidence]))
        self.mutate('activity',dict(deliveryId='DI-1',activityId='implement',status='running',session='actual-author',coordinatorSession='coordinator',actionKey='core'))

    def next(self):
        return prepare(self.repo,self.document,self.token,{},graph=lambda identifier:s.project_graph(self.repo,self.document,self.token,identifier),
            quality=lambda d:s._quality_assessment(self.repo,d,core_only=d['status']=='in_progress'))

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

    def test_normal_path_activates_actual_coordinator_before_dispatch(self):
        self.current_plan();d=self.document['deliveries'][0]
        r=s.execute(self.repo,'approve',dict(deliveryId='DI-1',authority=self.authority(d['scopeSha256'])),self.token)
        self.document=r['document'];self.token=r['storeSha256']
        self.assertEqual(self.next()['nextAction']['operation'],'orchestrate')
        self.go('activate-actual-current-coordinator',dict(dispatchers=[dict(session='coordinator',
            capability=dict(id='aim-native-orchestrator',version='4.9.0'),evidence=[self.evidence])],evidence=[self.evidence]))
        self.assertEqual(self.document['deliveries'][0]['orchestrationActivation']['coordinatorSession'],'coordinator')
        self.assertEqual(self.document['orchestration']['campaigns'][0]['attempts'],[])
        self.assertEqual(self.next()['nextAction']['requestTemplate']['status'],'running')

    def test_normal_path_selects_missing_quality_before_review_without_new_work(self):
        self.active(measured=False);self.checkpoint();self.review();self.go('expand-before-quality',{})
        self.go('complete-observed-core',dict(sourcePaths=['app.py'],evidence=[self.evidence]))
        self.mutate('activity',dict(deliveryId='DI-1',activityId='integrate-review',status='running',session='final-independent-reviewer',coordinatorSession='coordinator',actionKey='final-review'))
        self.mutate('activity',dict(deliveryId='DI-1',activityId='integrate-review',status='completed',session='final-independent-reviewer',attempt=1,sourcePaths=['app.py'],evidence=[self.evidence]))
        c=self.next();self.assertEqual(c['nextAction']['operation'],'measure')
        before=copy.deepcopy(self.document['deliveries'][0]['activityReceipts']);resources=copy.deepcopy(self.document['orchestration'])
        d=self.document['deliveries'][0]
        ref=self.artifact('observed-quality.json',json.dumps(dict(qualityMeasurementVersion='1.0',measurements=[],qualityCheckVersion='1.0',
            context=dict(scopeSha256=d['scopeSha256'],productBindingsSha256=s.digest([self.binding])),
            checks=[dict(checkId='QC-JOURNEY',observed=dict(recoverable=1,explainable=1))])))
        self.go('record-quality-in-normal-route',dict(sourcePaths=['app.py'],qualityMeasurements=[ref]))
        self.assertEqual(self.next()['nextAction']['operation'],'review')
        self.assertEqual(self.document['deliveries'][0]['activityReceipts'],before)
        self.assertEqual(self.document['orchestration'],resources)

    def test_legacy_phase_graph_is_not_an_executable_activity(self):
        fixture.StoryDeliveryTests.plan(self)
        self.mutate('approve',dict(deliveryId='DI-1',authority=self.authority(self.document['deliveries'][0]['scopeSha256'])))
        c=self.next()
        self.assertEqual(c['nextAction']['operation'],'review')
        self.assertIsNone(c['context']['originalRequest'])
        board=s.project_story_board(self.repo)
        self.assertTrue(board['valid'],board['issues'])
        self.assertEqual(board['continuation']['nextAction']['operation'],'review')

    def test_explicit_independent_request_defers_stale_old_product_without_forced_rework(self):
        import test_aim_review_proof as final
        from aim_quality.source_request import publish
        c=final.ReviewProofTests();c.setUp();self.addCleanup(c.doCleanups);c.incident();c.repair()
        c.mutate('validate',dict(deliveryId='DI-1',evidence=[c.request['handoff']]))
        c.mutate('acceptance',dict(deliveryId='DI-1',evidence=[c.evidence],criteria=[dict(storyId='US-BUYER',criterionId='AC-1',evidence=[c.evidence])]))
        original=copy.deepcopy(c.document['deliveries'][0]);resources=copy.deepcopy(c.document['orchestration'])
        (c.repo/'app.py').write_text('Later independently requested work; old readiness is not asserted.')
        ref=publish(c.repo,dict(version=1,request=dict(kind='user',threadId='SYNTHETIC-owner',messageId='M-NEXT',text='Continue independently requested new work; preserve old pending decision.'),references=[],decisiveOutcomes=[dict(id='OUT-NEXT',text='Deliver independent next result.')],nonGoals=[]))
        selection=dict(nextRequest=ref)
        process=subprocess.run([sys.executable,str(fixture.ROOT/'scripts/aim_stories.py'),'--repo',str(c.repo),'continuation-context'],input=json.dumps(selection),text=True,capture_output=True)
        self.assertEqual(process.returncode,0,process.stderr);context=json.loads(process.stdout)
        template=context['nextAction']['requestTemplate'];self.assertEqual(template['action'],'defer')
        proof=c.artifact('independent-request-authority.md','Synthetic actual request authorizes separate next work; preserve pending old acceptance and all resources.')
        result=s.execute(c.repo,'continue',dict(operationId='independent-next-with-stale-old-product',contextSha256=context['contextSha256'],selection=selection,
            input=dict(reason='Continue separate authorized request without claiming current old readiness.',authority=c.authority(template['contextSha256'],proof))),c.token)
        self.assertEqual(result['document']['deliveries'][0],original)
        self.assertEqual(result['document']['orchestration'],resources)
        self.assertEqual(result['deferredDeliveries'][0]['currentReadiness'],'not_asserted')

    def test_normal_path_recovers_completed_review_proof_at_each_readiness_phase(self):
        import test_aim_review_proof as final
        for phase in ('review','validation','acceptance'):
            with self.subTest(phase=phase):
                c=final.ReviewProofTests();c.setUp();self.addCleanup(c.doCleanups);c.incident();c.repair()
                if phase in {'validation','acceptance'}:c.mutate('validate',dict(deliveryId='DI-1',evidence=[c.request['handoff']]))
                if phase=='acceptance':c.mutate('acceptance',dict(deliveryId='DI-1',evidence=[c.evidence],criteria=[dict(storyId='US-BUYER',criterionId='AC-1',evidence=[c.evidence])]))
                original=copy.deepcopy(c.document['deliveries'][0]['activityReceipts']);resources=copy.deepcopy(c.document['orchestration'])
                (c.repo/c.request['handoff']['path']).write_text('Externally damaged current final proof; product unchanged.')
                replacement=c.handoff(notes='Truthful replacement publication of the actual unchanged review.')
                process=subprocess.run([sys.executable,str(fixture.ROOT/'scripts/aim_stories.py'),'--repo',str(c.repo),'continuation-context'],input='{}',text=True,capture_output=True)
                self.assertEqual(process.returncode,0,process.stderr);context=json.loads(process.stdout)
                self.assertEqual(context['nextAction']['operation'],'repair-review')
                result=s.execute(c.repo,'continue',dict(operationId='readiness-proof-recovery-'+phase,
                    contextSha256=context['contextSha256'],input=dict(handoff=replacement,reason='Preserve actual stale-proof anomaly and all earlier resources.')),c.token)
                self.assertEqual(result['document']['deliveries'][0]['activityReceipts'],original)
                self.assertEqual(result['document']['orchestration'],resources)
                self.assertEqual(result['document']['deliveries'][0]['status'],'review')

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
