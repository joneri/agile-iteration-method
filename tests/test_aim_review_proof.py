"""Real CAS/CLI controls for immutable final handoff and legacy proof recovery."""
import copy
import hashlib
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_aim_stories as fixture
import test_aim_orchestration_runtime as native
import aim_stories as stories
from aim_quality.orchestration import construct_default_graph
from aim_quality.orchestration_runtime import prepare_plan, assessment, campaign_for
from aim_quality.review_proof import digest, repair_scope


class ReviewProofTests(unittest.TestCase):
    setUp = fixture.StoryDeliveryTests.setUp
    artifact = fixture.StoryDeliveryTests.artifact
    mutate = fixture.StoryDeliveryTests.mutate
    authority = fixture.StoryDeliveryTests.authority
    activate = native.NativeRuntimeTests.activate
    start = native.NativeRuntimeTests.start
    finish = native.NativeRuntimeTests.finish

    def prepare(self, native_plan=True):
        graph = construct_default_graph('cohesive_delivery',
            [dict(id='INT-ACCESS', requirement=self.document['intents'][0]['statement'], paths=['app.py'])],
            dict(session='native-coordinator', capability=dict(id='aim-native-orchestrator',version='4.8.0'),
                 permittedDecisions=['continue_bounded','request_owner_choice']),
            dict(delegationAllowed=False,maxWorkers=1,checkpointAttemptBudget=1))
        core = copy.deepcopy(graph['nodes'][1]);core.update(id='core-review',kind='read',dependsOn=[])
        graph['nodes'].insert(1,core);graph['nodes'][-1]['dependsOn']=['implement','core-review']
        plan=prepare_plan(graph,{'US-BUYER':['INT-ACCESS']})
        if not native_plan:
            plan.pop('orchestration')
        self.mutate('plan',dict(id='DI-1',title='Original outcome',goal='Recover and explain an order.',
            storyIds=['US-BUYER'],planEvidence=[self.plan_evidence],
            executionPlan=plan))
        self.mutate('approve',dict(deliveryId='DI-1',authority=self.authority(self.document['deliveries'][0]['scopeSha256'])))
        def start(activity,session,key):
            if native_plan:
                self.start(activity=activity,session=session,key=key)
            else:
                self.mutate('activity',dict(deliveryId='DI-1',activityId=activity,status='running',session=session))
        if native_plan:
            self.activate()
        start('implement','worker-a','implement');self.finish()
        start('core-review','reviewer-session','assess-core')
        self.mutate('activity',dict(deliveryId='DI-1',activityId='core-review',status='completed',
            session='reviewer-session',attempt=1,sourcePaths=['app.py'],evidence=[self.evidence]))
        start('integrate-review','reviewer-session','integrated-review')

    def input(self, **changes):
        request = dict(deliveryId='DI-1',activityId='integrate-review',attempt=1,finalized=True,
            sourcePaths=['app.py'],implementer=dict(id='author',session='worker-a'),
            reviewer=dict(id='reviewer',session='reviewer-session'),reviewMode='independent',findings=[],
            outcomeAssessment=dict(status='met',summary='The complete original recovery task works through the actual consumer.'))
        request.update(changes)
        return request

    def handoff(self, **changes):
        record=stories.review_record(self.repo,self.input(**changes),self.token,handoff=True)
        return stories.save_review_record(self.repo,record)

    def incident(self, native_plan=True):
        self.prepare(native_plan)
        self.raw=self.artifact('legacy-raw.json',json.dumps({'assessment':'initial completed legacy review'}))
        # A serialized pre-upgrade history, not a bypass of the new completion
        # control under test. The actual released runtime allowed this receipt.
        d=self.document['deliveries'][0];r=d['activityReceipts'][-1]
        r.update(status='completed',sourceBindings=[self.binding],evidence=[self.raw])
        payload=(json.dumps(self.document,indent=2)+'\n').encode()
        stories.validate_document(self.document)
        (self.repo/stories.FILE).write_bytes(payload);self.token=hashlib.sha256(payload).hexdigest()
        self.mutate('review',dict(deliveryId='DI-1',sourcePaths=['app.py']))
        (self.repo/self.raw['path']).write_text('Later reviewer additions; no product change.\n')
        self.original_receipts=copy.deepcopy(self.document['deliveries'][0]['activityReceipts'])
        self.original_campaign=copy.deepcopy(self.document.get('orchestration'))
        self.request=dict(deliveryId='DI-1',activityId='integrate-review',attempt=1,
            receiptSha256=digest(self.original_receipts[-1]),handoff=self.handoff(),
            coordinatorSession='native-coordinator' if native_plan else None,reason='Finalize existing independent review on unchanged product; retain premature binding.')

    def repair(self, request=None):
        result=stories.execute(self.repo,'repair-review',self.request if request is None else request,self.token)
        self.document=result['document'];self.token=result['storeSha256'];return result

    def reject(self, request, pattern):
        before=(self.repo/stories.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,pattern):
            stories.execute(self.repo,'repair-review',request,self.token)
        self.assertEqual((self.repo/stories.FILE).read_bytes(),before)

    def test_completion_requires_finalized_handoff_and_later_draft_append_is_harmless(self):
        self.prepare()
        raw=self.artifact('raw.json','{}')
        request=dict(deliveryId='DI-1',activityId='integrate-review',status='completed',session='reviewer-session',
                     attempt=1,sourcePaths=['app.py'],evidence=[raw])
        before=(self.repo/stories.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,'immutable|finalized'):
            stories.execute(self.repo,'activity',request,self.token)
        self.assertEqual((self.repo/stories.FILE).read_bytes(),before)
        with self.assertRaisesRegex(ValueError,'explicitly finalize'):
            self.handoff(finalized=False)
        handoff=self.handoff()
        result=stories.execute(self.repo,'activity',{**request,'evidence':[handoff]},self.token)
        self.document=result['document'];self.token=result['storeSha256']
        (self.repo/raw['path']).write_text('The original mutable draft changed again.')
        graph=stories.project_story_board(self.repo)['executionGraph']
        self.assertTrue(all(a['status']=='completed' for a in graph['activities']))

    def test_exact_legacy_incident_recovers_at_exhausted_budget_and_accepts_real_fixture_decision(self):
        self.incident()
        graph=stories.project_story_board(self.repo)['executionGraph']
        self.assertIn('repair-review',graph['activities'][-1]['reason'])
        before=assessment(campaign_for(self.document,'INT-ACCESS'))
        self.assertTrue(before['budgetExhausted']);self.assertEqual(before['totalAttempts'],1)
        with self.assertRaisesRegex(ValueError,'stale execution'):
            stories.execute(self.repo,'validate',dict(deliveryId='DI-1',evidence=[self.request['handoff']]),self.token)
        result=self.repair();d=self.document['deliveries'][0]
        self.assertEqual(d['activityReceipts'],self.original_receipts)
        self.assertEqual(self.document['orchestration'],self.original_campaign)
        self.assertEqual(len(d['reviewProofCorrections']),1)
        anomaly=d['reviewProofCorrections'][0]['observedEvidence'][0]
        self.assertEqual(anomaly['expectedSha256'],self.raw['sha256'])
        self.assertNotEqual(anomaly['observedSha256'],self.raw['sha256'])
        self.assertFalse(result['idempotent'])
        from aim_quality.orchestration_runtime import _check_receipt_dependencies
        _check_receipt_dependencies(d,dict(dependencies=[dict(activityId='integrate-review',attempt=1,
            receiptSha256=digest(self.original_receipts[-1]))]),lambda ref: stories._ref(self.repo,ref,product=True))
        (self.repo/self.raw['path']).write_text('An unrelated later append to the retired raw path.')
        before_bytes=(self.repo/stories.FILE).read_bytes();retry=self.repair()
        self.assertTrue(retry['idempotent']);self.assertEqual((self.repo/stories.FILE).read_bytes(),before_bytes)
        criteria=[dict(storyId='US-BUYER',criterionId='AC-1',evidence=[self.evidence])]
        result=stories.execute(self.repo,'validate',dict(deliveryId='DI-1',evidence=[self.request['handoff']],
            acceptance=dict(evidence=[self.evidence],criteria=criteria)),self.token)
        d=result['document']['deliveries'][0]
        result=stories.execute(self.repo,'accept',dict(deliveryId='DI-1',
            authority=self.authority(d['acceptanceSha256'],self.acceptance)),result['storeSha256'])
        self.assertEqual(result['document']['deliveries'][0]['status'],'accepted')
        self.assertEqual(result['document']['orchestration'],self.original_campaign)
        self.document=result['document'];self.token=result['storeSha256']
        story=copy.deepcopy(self.request_for_next())
        self.mutate('refine',dict(stories=[story]))
        self.mutate('plan',dict(id='DI-NEXT',title='Next requested stage',goal='Retain a draft.',
            storyIds=['US-LATER'],planEvidence=[self.plan_evidence]))
        self.assertEqual(self.document['deliveries'][-1]['status'],'planned')

    def request_for_next(self):
        story=copy.deepcopy(next(s for s in self.document['stories'] if s['id']=='US-LATER'))
        return {k:v for k,v in {**story,'status':'ready'}.items() if k not in {'revision','originalAcceptanceCriteria'}}

    def test_wrong_actor_receipt_attempt_scope_or_product_rejects_without_partial_write(self):
        self.incident()
        for change,pattern in [({'coordinatorSession':'other'},'activated coordinator'),
                               ({'receiptSha256':'0'*64},'exact original'),
                               ({'attempt':2},'does not exist'),
                               ({'activityId':'implement'},'Only final-review')]:
            self.reject({**self.request,**change},pattern)
        (self.repo/'app.py').write_text('Product changed after the reviewed candidate.\n')
        self.reject(self.request,'Source|Evidence changed')

    def test_current_independent_negative_review_can_be_recorded_but_not_accepted(self):
        self.incident()
        handoff=self.handoff(findings=[dict(id='F1',severity='material',status='open',description='Required state is lost.')],
            outcomeAssessment=dict(status='gap',summary='A required product behavior is missing.'))
        self.repair({**self.request,'handoff':handoff})
        before=(self.repo/stories.FILE).read_bytes()
        # A later positive formal report cannot hide the active negative handoff.
        positive=fixture.review_evidence(self)
        with self.assertRaisesRegex(ValueError,'material|outcome remains gap'):
            stories.execute(self.repo,'validate',dict(deliveryId='DI-1',evidence=[positive]),self.token)
        self.assertEqual((self.repo/stories.FILE).read_bytes(),before)

    def test_explicit_scoped_human_repair_operator_preserves_coordinator(self):
        self.incident();request={**self.request,'operatorSession':'actual-maintenance-session'}
        request['authority']=self.authority(repair_scope(self.document['deliveries'][0],request))
        self.repair(request)
        self.assertEqual(self.document['deliveries'][0]['orchestrationActivation']['coordinatorSession'],'native-coordinator')

    def test_unscoped_operator_or_same_author_handoff_cannot_repair(self):
        self.incident()
        self.reject({**self.request,'operatorSession':'other'},'scoped human')
        with self.assertRaisesRegex(ValueError,'distinct|[Ii]ndependent|separation'):
            self.handoff(reviewer=dict(id='author',session='worker-a'))

    def test_mutated_handoff_and_unrelated_core_proof_still_block(self):
        self.incident()
        path=self.repo/self.request['handoff']['path'];old=path.read_bytes();path.write_bytes(old+b' ')
        self.reject(self.request,'Evidence changed')
        path.write_bytes(old)
        core=next(r for r in self.document['deliveries'][0]['activityReceipts'] if r['activityId']=='core-review')
        (self.repo/core['evidence'][0]['path']).write_text('Unrelated core evidence changed.')
        self.reject(self.request,'stale execution')

    def test_product_change_during_verification_is_atomic(self):
        self.incident();original=stories._finish_verification
        def mutate(repo,cache):
            (self.repo/'app.py').write_text('Concurrent product edit.')
            return original(repo,cache)
        with patch.object(stories,'_finish_verification',side_effect=mutate):
            self.reject(self.request,'changed during verification')

    def test_retired_proof_change_or_reappearance_during_repair_rejects_atomically(self):
        self.incident();original=stories._finish_verification
        def append(repo,cache):
            (self.repo/self.raw['path']).write_text('Concurrent final addition.')
            return original(repo,cache)
        with patch.object(stories,'_finish_verification',side_effect=append):
            self.reject(self.request,'changed during verification')
        (self.repo/self.raw['path']).unlink()
        with patch.object(stories,'_finish_verification',side_effect=append):
            self.reject(self.request,'changed during verification')
        (self.repo/self.raw['path']).unlink()
        self.repair()
        self.assertIsNone(self.document['deliveries'][0]['reviewProofCorrections'][0]['observedEvidence'][0]['observedSha256'])

    def test_successive_proof_corrections_retain_chain_and_original_receipt(self):
        self.incident();self.repair()
        first=self.repo/self.request['handoff']['path']
        first.write_bytes(first.read_bytes()+b' ')
        second={**self.request,'handoff':self.handoff(notes='Final clarification without changing the product assessment.')}
        self.repair(second)
        d=self.document['deliveries'][0]
        self.assertEqual(d['activityReceipts'],self.original_receipts)
        self.assertEqual(d['reviewProofCorrections'][1]['previousEvidence'],[self.request['handoff']])
        first.unlink()
        stories.load(self.repo,check_evidence=True)
        stories.execute(self.repo,'validate',dict(deliveryId='DI-1',evidence=[second['handoff']]),self.token)
        forged=copy.deepcopy(self.document)
        forged['deliveries'][0]['reviewProofCorrections'][1]['observedEvidence'][0]['expectedSha256']='0'*64
        with self.assertRaisesRegex(ValueError,'anomaly changed'):
            stories.validate_document(forged)

    def test_hidden_recorded_implementer_and_live_work_cannot_repair(self):
        self.incident()
        ref=self.handoff(implementer=dict(id='unrelated',session='unrelated-session'))
        self.reject({**self.request,'handoff':ref},'disclose every recorded')
        # A real running prerequisite/newer attempt cannot be papered over.
        d=self.document['deliveries'][0];d['activityReceipts'][-1]['status']='running'
        payload=(json.dumps(self.document,indent=2)+'\n').encode()
        (self.repo/stories.FILE).write_bytes(payload);self.token=hashlib.sha256(payload).hexdigest()
        self.reject(self.request,'terminal receipt')

    def test_existing_unrelated_owner_block_is_preserved(self):
        self.incident()
        self.mutate('block',dict(deliveryId='DI-1',reason='Unrelated pending owner scope decision.'))
        self.repair()
        d=self.document['deliveries'][0]
        self.assertEqual((d['status'],d['blockedFrom'],d['reason']),
                         ('blocked','review','Unrelated pending owner scope decision.'))
        self.assertTrue(all(a['status']=='completed' for a in stories.project_story_board(self.repo)['executionGraph']['activities']))
        with self.assertRaisesRegex(ValueError,'phase|[Rr]eview|blocked|[Vv]alidation'):
            stories.execute(self.repo,'validate',dict(deliveryId='DI-1',evidence=[self.request['handoff']]),self.token)

    def test_graph_without_native_activation_requires_actual_human_repair_authority(self):
        self.incident(native_plan=False)
        self.reject(self.request,'operator session')
        request={**self.request,'operatorSession':'actual-authorized-maintenance'}
        request['authority']=self.authority(repair_scope(self.document['deliveries'][0],request))
        self.repair(request)
        self.assertNotIn('orchestration',self.document)
        self.assertEqual(self.document['deliveries'][0]['activityReceipts'],self.original_receipts)
        stories.execute(self.repo,'validate',dict(deliveryId='DI-1',evidence=[request['handoff']]),self.token)

    def test_real_cli_publishes_handoff_without_mutating_the_ledger(self):
        self.prepare();before=(self.repo/stories.FILE).read_bytes()
        result=subprocess.run([sys.executable,str(fixture.ROOT/'scripts/aim_stories.py'),'--repo',str(self.repo),
            'review-handoff','--expected-sha256',self.token],input=json.dumps(self.input()),text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        ref=json.loads(result.stdout);self.assertEqual(hashlib.sha256((self.repo/ref['path']).read_bytes()).hexdigest(),ref['sha256'])
        self.assertEqual((self.repo/stories.FILE).read_bytes(),before)


if __name__=='__main__':
    unittest.main()
