"""Actual CAS recovery of Reviewer read proof while product descendants wait."""
import copy
import hashlib
import json
import unittest

import test_aim_stories as fixture
import test_aim_orchestration_runtime as native
import test_aim_binding_relocation as relocation
import aim_stories as stories
from aim_quality.graph import project_graph
from aim_quality.orchestration import construct_default_graph
from aim_quality.orchestration_runtime import assessment, campaign_for, prepare_plan
from aim_quality.review_proof import (digest, effective_evidence, is_review_task,
                                      read_handoff, requirements)
from aim_quality.source_request import publish, bind_context


class EarlyReviewProofTests(unittest.TestCase):
    setUp = fixture.StoryDeliveryTests.setUp
    artifact = fixture.StoryDeliveryTests.artifact
    mutate = fixture.StoryDeliveryTests.mutate
    authority = fixture.StoryDeliveryTests.authority
    activate = native.NativeRuntimeTests.activate
    start = native.NativeRuntimeTests.start
    finish = native.NativeRuntimeTests.finish

    def prepare(self, role='reviewer', *, sibling=False):
        graph=construct_default_graph('cohesive_delivery',
            [dict(id='INT-ACCESS',requirement=self.document['intents'][0]['statement'],paths=['app.py'])],
            dict(session='native-coordinator',capability=dict(id='aim-native-orchestrator',version='4.8.0'),
                 permittedDecisions=['continue_bounded','request_owner_choice']),
            dict(delegationAllowed=False,maxWorkers=1,checkpointAttemptBudget=1 if role=='reviewer' else 2))
        core=copy.deepcopy(graph['nodes'][-1]);core.update(id='core-review',kind='read',role=role,dependsOn=['implement'])
        graph['nodes'].insert(1,core);graph['nodes'][-1]['dependsOn']=['core-review']
        if sibling:
            graph['nodes'].insert(2, dict(core, id='second-review'))
            graph['nodes'][-1]['dependsOn'].append('second-review')
        self.mutate('plan',dict(id='DI-1',title='Repair actual early proof',goal='Keep the complete recovery outcome.',
            storyIds=['US-BUYER'],planEvidence=[self.plan_evidence],
            executionPlan=prepare_plan(graph,{'US-BUYER':['INT-ACCESS']})))
        self.mutate('approve',dict(deliveryId='DI-1',authority=self.authority(self.document['deliveries'][0]['scopeSha256'])))
        self.activate();self.start();self.finish()
        self.start(activity='core-review',session='actual-core-reviewer',key='assess-real-core')

    def input(self, **changes):
        result=dict(deliveryId='DI-1',activityId='core-review',attempt=1,finalized=True,sourcePaths=['app.py'],
            implementer=dict(id='author',session='worker-a'),reviewer=dict(id='reviewer',session='actual-core-reviewer'),
            reviewMode='independent',findings=[],
            outcomeAssessment=dict(status='met',summary='Synthetic fixture: actual core assessment, complete outcome remains required.'))
        result.update(changes);return result

    def handoff(self, **changes):
        return stories.save_review_record(self.repo,stories.review_record(self.repo,self.input(**changes),self.token,handoff=True))

    def persist_history(self):
        # A serialized pre-upgrade history, just like the released incident. New
        # activity completion must use a handoff; tests do not bypass that gate.
        stories.validate_document(self.document)
        payload=(json.dumps(self.document,indent=2)+'\n').encode()
        (self.repo/stories.FILE).write_bytes(payload);self.token=hashlib.sha256(payload).hexdigest()

    def incident(self, role='reviewer', assessment=None):
        self.prepare(role)
        self.raw=self.artifact('early-raw.json',json.dumps({'assessment':'prematurely bound earlier review'}))
        receipt=self.document['deliveries'][0]['activityReceipts'][-1]
        receipt.update(status='completed',sourceBindings=[self.binding],evidence=[self.raw])
        if assessment is not None:receipt['reviewAssessment']=copy.deepcopy(assessment)
        self.persist_history()
        (self.repo/self.raw['path']).write_text('The reviewer appended final assessment; product did not change.\n')
        self.original_receipts=copy.deepcopy(self.document['deliveries'][0]['activityReceipts'])
        self.original_campaign=copy.deepcopy(self.document['orchestration'])
        if role=='reviewer':
            self.request=dict(deliveryId='DI-1',activityId='core-review',attempt=1,
                receiptSha256=digest(receipt),handoff=self.handoff(**(assessment or {})),
                coordinatorSession='native-coordinator',reason='Finalize this actual early assessment; preserve premature proof and current product.')

    def repair(self, request=None):
        result=stories.execute(self.repo,'repair-review',self.request if request is None else request,self.token)
        self.document=result['document'];self.token=result['storeSha256'];return result

    def reject(self, request, pattern):
        before=(self.repo/stories.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,pattern):stories.execute(self.repo,'repair-review',request,self.token)
        self.assertEqual((self.repo/stories.FILE).read_bytes(),before)

    def test_early_repair_keeps_pending_descendant_and_terminal_history_at_exhausted_budget(self):
        self.incident();result=self.repair();delivery=self.document['deliveries'][0]
        self.assertFalse(result['idempotent'])
        self.assertEqual(delivery['activityReceipts'],self.original_receipts)
        self.assertEqual(self.document['orchestration'],self.original_campaign)
        states={a['id']:a['status'] for a in project_graph(self.repo,self.document,self.token)['activities']}
        self.assertEqual(states['core-review'],'completed');self.assertIn(states['integrate-review'],{'ready','pending'})
        self.assertEqual(delivery['status'],'in_progress');self.assertNotIn('acceptance',delivery)
        correction=delivery['reviewProofCorrections'][0]
        self.assertEqual(correction['oldEvidence'],[self.raw])
        self.assertNotEqual(correction['observedEvidence'][0]['observedSha256'],self.raw['sha256'])
        before=(self.repo/stories.FILE).read_bytes();self.assertTrue(self.repair()['idempotent'])
        self.assertEqual((self.repo/stories.FILE).read_bytes(),before)
        self.start(activity='integrate-review',session='final-reviewer',key='assess-complete-product')
        self.assertEqual(assessment(campaign_for(self.document,'INT-ACCESS'))['totalAttempts'],1)

    def test_only_explicit_reviewer_read_can_publish_or_repair_assessment(self):
        self.incident(role='dev')
        with self.assertRaisesRegex(ValueError,'typed reviewer'):
            self.handoff()
        arbitrary={a['id']:a for a in self.document['deliveries'][0]['executionPlan']['activities']}['core-review']
        self.assertFalse(is_review_task(arbitrary));self.assertTrue(is_review_task(dict(kind='review',role='reviewer')))
        receipt=self.document['deliveries'][0]['activityReceipts'][-1]
        self.reject(dict(deliveryId='DI-1',activityId='core-review',attempt=1,receiptSha256=digest(receipt),
            handoff=self.evidence,coordinatorSession='native-coordinator',reason='Not an actual review.'),'typed reviewer')

    def test_current_reviewed_subset_is_allowed_but_changed_or_missing_member_rejects(self):
        self.incident();extra=self.repo/'other.py';extra.write_text('Unrelated later product coverage.\n')
        extra_binding=dict(path='other.py',sha256=hashlib.sha256(extra.read_bytes()).hexdigest())
        self.document['deliveries'][0]['productBindings']=[self.binding,extra_binding];self.persist_history()
        self.repair()
        self.assertEqual(self.document['deliveries'][0]['productBindings'],[self.binding,extra_binding])
        # A second incident cannot replace the exact product bytes it assessed.
        (self.repo/self.request['handoff']['path']).write_bytes(b'changed effective proof')
        next_request={**self.request,'handoff':self.handoff(notes='Second exact assessment publication.')}
        self.document['deliveries'][0]['productBindings']=[extra_binding];self.persist_history()
        self.reject(next_request,'replace reviewed product bindings')
        self.document['deliveries'][0]['productBindings']=[self.binding,extra_binding];self.persist_history()
        (self.repo/'app.py').write_text('Changed reviewed product.\n')
        self.reject(next_request,'Source|Evidence changed')

    def test_an_actual_running_descendant_cannot_be_papered_over(self):
        self.incident();self.repair()
        self.start(activity='integrate-review',session='final-reviewer',key='actual-final-review')
        self.request['handoff']=self.handoff(notes='Clarify without stopping actual work.')
        self.reject(self.request,'actual running work')

    def test_unrelated_stale_implementation_proof_is_not_retired_by_early_repair(self):
        self.incident()
        prerequisite=self.document['deliveries'][0]['activityReceipts'][0]
        (self.repo/prerequisite['evidence'][0]['path']).write_text('Unrelated completed implementation evidence changed.\n')
        self.reject(self.request,'stale|unresolved|prerequisite')

    def test_continuation_retries_failed_sibling_before_repairing_damaged_review_proof(self):
        from aim_quality.continuation import prepare
        self.prepare(sibling=True)
        self.finish(activity='core-review')
        first = self.document['deliveries'][0]['activityReceipts'][-1]
        self.start(activity='second-review', session='second-reviewer', key='check-other-behavior')
        self.mutate('activity', dict(deliveryId='DI-1', activityId='second-review', attempt=1,
            session='second-reviewer', status='failed', reason='Host attempt ended before completing the assessment.'))
        (self.repo / first['evidence'][0]['path']).write_text('Damaged first review proof.')

        def context():
            return prepare(self.repo, self.document, self.token, {},
                graph=lambda identifier: project_graph(self.repo, self.document, self.token, identifier))

        c = context()
        self.assertEqual(c['nextAction']['operation'], 'activity')
        self.assertEqual(c['nextAction']['requestTemplate']['activityId'], 'second-review')
        self.mutate('continue', dict(operationId='retry-sibling', contextSha256=c['contextSha256'],
            input=dict(session='second-reviewer', actionKey='repeat-incomplete-assessment')))
        self.finish(activity='second-review')
        c = context()
        self.assertEqual(c['nextAction']['operation'], 'repair-review')
        self.mutate('continue', dict(operationId='restore-first-proof', contextSha256=c['contextSha256'],
            input=dict(reason='Restore the actual first review after its sibling finished.',
                       handoff=self.handoff(notes='Final assessment of unchanged reviewed product.'))))
        self.assertEqual(context()['nextAction']['requestTemplate']['activityId'], 'integrate-review')
        self.assertEqual(len([r for r in self.document['deliveries'][0]['activityReceipts']
                              if r['activityId'] == 'core-review']), 1)

    def test_known_negative_findings_and_original_gap_cannot_be_cleared_administratively(self):
        negative=dict(findings=[dict(id='F-LOSS',severity='material',status='open',description='Required recovery state is lost.')],
            outcomeAssessment=dict(status='gap',summary='Synthetic fixture: the original requested outcome is incomplete.'))
        self.incident(assessment=negative)
        # A helper can publish a declaration; consuming it must retain known negative assessment.
        positive=self.handoff();self.reject({**self.request,'handoff':positive},'known open material')
        no_gap=self.handoff(findings=negative['findings']);self.reject({**self.request,'handoff':no_gap},'known product outcome gap')
        self.repair();delivery=self.document['deliveries'][0];receipt=delivery['activityReceipts'][-1]
        self.assertEqual(receipt['reviewAssessment'],negative)
        def read(ref):return (self.repo/stories._ref(self.repo,ref)['path']).read_bytes()
        with self.assertRaisesRegex(ValueError,'material|outcome remains gap'):
            read_handoff(self.repo,delivery,receipt,effective_evidence(delivery,receipt)[0],receipt['sourceBindings'],read,eligible=True)

    def test_early_read_does_not_assert_delivery_first_use(self):
        self.review_options = {"coldStart": "QC-JOURNEY"}
        self.prepare()
        handoff = self.handoff()
        result = stories.execute(self.repo, "activity", dict(deliveryId="DI-1", activityId="core-review",
            attempt=1, status="completed", session="actual-core-reviewer", sourcePaths=["app.py"],
            evidence=[handoff]), self.token)
        self.assertEqual(result["document"]["deliveries"][0]["activityReceipts"][-1]["status"], "completed")

    def test_actual_negative_completion_snapshots_assessment_before_proof_damage(self):
        self.prepare()
        negative=dict(findings=[dict(id='F-REAL',severity='material',status='open',description='Required state fails in this actual assessment.')],
            outcomeAssessment=dict(status='unproven',summary='Synthetic fixture: the original integrated recovery outcome is unproven.'))
        handoff=self.handoff(**negative)
        result=stories.execute(self.repo,'activity',dict(deliveryId='DI-1',activityId='core-review',attempt=1,
            status='completed',session='actual-core-reviewer',sourcePaths=['app.py'],evidence=[handoff]),self.token)
        self.document=result['document'];self.token=result['storeSha256']
        receipt=self.document['deliveries'][0]['activityReceipts'][-1]
        self.assertEqual(receipt['reviewAssessment'],negative)
        original=copy.deepcopy(receipt)
        report=json.loads((self.repo/handoff['path']).read_bytes())
        (self.repo/handoff['path']).write_bytes(b'Damaged immutable assessment publication.')
        report.update(findings=[],outcomeAssessment=dict(status='met',summary='Unsupported administrative relabelling.'))
        replacement=stories.save_review_record(self.repo,report)
        request=dict(deliveryId='DI-1',activityId='core-review',attempt=1,receiptSha256=digest(receipt),
            handoff=replacement,coordinatorSession='native-coordinator',reason='Replace proof without product change.')
        self.reject(request,'known open material')
        self.assertEqual(self.document['deliveries'][0]['activityReceipts'][-1],original)

    def test_repair_cannot_substitute_reviewer_or_trivial_self_review(self):
        self.incident()
        other=self.handoff(reviewer=dict(id='other',session='unrelated-reviewer'))
        self.reject({**self.request,'handoff':other},'actual reviewer')
        report=json.loads((self.repo/self.request['handoff']['path']).read_bytes())
        report.update(reviewMode='self',implementers=[dict(id='reviewer',session='actual-core-reviewer')],
                      exception=dict(kind='trivial',reason='A declaration cannot waive early independence.'))
        forged=stories.save_review_record(self.repo,report)
        self.reject({**self.request,'handoff':forged},'independent|self|exception|separation')

    def test_requirements_bind_exact_actual_source_beyond_interpreted_story(self):
        self.prepare();delivery=copy.deepcopy(self.document['deliveries'][0]);legacy=requirements(delivery)
        self.assertNotIn('sourceRequest',legacy)
        source=dict(version=1,request=dict(kind='user',threadId='real-thread',messageId='real-user',
            text='  Implement all six; retain this exact line.\r\n'),references=[dict(kind='assistant-proposal',
            threadId='real-thread',messageId='adopted-proposal',text='The six-point antecedent is actual quoted source.\n')],
            decisiveOutcomes=[dict(id='OUT-COMPLETE',text='Preserve complete requested behavior.')],nonGoals=[])
        ref=publish(self.repo,source)
        delivery['requestContext']=bind_context(self.repo,dict(sourceRequest=ref,outcomeCriteria={'OUT-COMPLETE':['US-BUYER/AC-1']}),
            delivery['stories'],bind_reference=lambda r:stories._ref(self.repo,r),
            read_reference=lambda r:(self.repo/r['path']).read_bytes())
        full=requirements(delivery,self.repo)
        self.assertEqual(full['sourceRequest'],source);self.assertEqual(full['requestContext'],delivery['requestContext'])
        self.assertEqual({k:v for k,v in full.items() if k not in {'requestContext','sourceRequest'}},legacy)
        with self.assertRaisesRegex(ValueError,'repository context'):requirements(delivery)
        (self.repo/ref['path']).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError,'changed'):requirements(delivery,self.repo)


class RelocatedEarlyReviewProofTests(unittest.TestCase):
    setUp=fixture.StoryDeliveryTests.setUp
    artifact=fixture.StoryDeliveryTests.artifact
    mutate=fixture.StoryDeliveryTests.mutate
    authority=fixture.StoryDeliveryTests.authority
    activate=native.NativeRuntimeTests.activate
    start=native.NativeRuntimeTests.start
    finish=native.NativeRuntimeTests.finish
    refresh_core=relocation.BindingRelocationTests.refresh_core
    input=EarlyReviewProofTests.input
    handoff=EarlyReviewProofTests.handoff
    repair=EarlyReviewProofTests.repair
    reject=EarlyReviewProofTests.reject

    def relocated_incident(self):
        graph=construct_default_graph('maintenance_repair',
            [dict(id='INT-ACCESS',requirement=self.document['intents'][0]['statement'],paths=['app.py'])],
            dict(session='native-coordinator',capability=dict(id='aim-native-orchestrator',version='4.8.0'),
                permittedDecisions=['continue_bounded','request_owner_choice']),
            dict(delegationAllowed=False,maxWorkers=1,checkpointAttemptBudget=1))
        graph['nodes'][0]['role']='reviewer'
        self.mutate('plan',dict(id='DI-1',title='Preserve actual reviewed baseline',goal='Review original inputs and deliver current recovery.',
            storyIds=['US-BUYER'],planEvidence=[self.plan_evidence],
            executionPlan=prepare_plan(graph,{'US-BUYER':['INT-ACCESS']})))
        self.mutate('approve',dict(deliveryId='DI-1',authority=self.authority(self.document['deliveries'][0]['scopeSha256'])))
        self.activate();self.start(activity='diagnose',session='actual-core-reviewer',key='assess-original-inputs')
        original_handoff=self.handoff(activityId='diagnose')
        result=stories.execute(self.repo,'activity',dict(deliveryId='DI-1',activityId='diagnose',attempt=1,
            status='completed',session='actual-core-reviewer',sourcePaths=['app.py'],evidence=[original_handoff]),self.token)
        self.document=result['document'];self.token=result['storeSha256']
        self.original=copy.deepcopy(self.document['deliveries'][0]['activityReceipts'][0])
        self.baseline=self.repo/'.aim/baselines/reviewed-app.py';self.baseline.parent.mkdir(parents=True)
        self.baseline_bytes=(self.repo/'app.py').read_bytes();self.baseline.write_bytes(self.baseline_bytes)
        preserved=dict(path='.aim/baselines/reviewed-app.py',sha256=self.binding['sha256'])
        self.mutate('relocate-bindings',dict(deliveryId='DI-1',activityId='diagnose',attempt=1,
            receiptSha256=digest(self.original),mappings=[{'from':self.binding,'to':preserved}],
            reason='Retain exactly reviewed inputs before the separately planned downstream product write.',
            evidence=[self.artifact('baseline-proof.md','Synthetic fixture: retained input is byte-identical to the actual original review.')],
            coordinatorSession='native-coordinator'))
        self.start(activity='repair',key='implement-approved-new-product')
        (self.repo/'app.py').write_text('def recover(): return "new actual product"\n')
        self.finish(activity='repair')
        self.start(activity='integrate-review',session='final-reviewer',key='review-current-complete-product')
        self.finish(activity='integrate-review');self.refresh_core()
        self.mutate('review',dict(deliveryId='DI-1',sourcePaths=['app.py']))
        self.original_receipts=copy.deepcopy(self.document['deliveries'][0]['activityReceipts'])
        self.original_campaign=copy.deepcopy(self.document['orchestration'])
        self.current_product=copy.deepcopy(self.document['deliveries'][0]['productBindings'])
        # The finalized original proof is damaged after legitimate expansion;
        # its raw bytes are never redirected through the source relocation.
        self.raw=original_handoff
        target=self.repo/original_handoff['path'];target.write_bytes(target.read_bytes()+b' ')
        self.request=dict(deliveryId='DI-1',activityId='diagnose',attempt=1,receiptSha256=digest(self.original),
            handoff=self.handoff(activityId='diagnose',notes='Clarify the actual historical review without changing original inputs or current product.'),
            coordinatorSession='native-coordinator',reason='Replace only damaged proof; use the approved identical historical input.')

    def test_repair_after_real_baseline_relocation_and_downstream_write_keeps_current_product(self):
        self.relocated_incident();self.repair();delivery=self.document['deliveries'][0]
        self.assertEqual(delivery['activityReceipts'],self.original_receipts)
        self.assertEqual(delivery['productBindings'],self.current_product)
        self.assertEqual(self.document['orchestration'],self.original_campaign)
        self.assertNotEqual(self.current_product,self.original['sourceBindings'])
        report=json.loads((self.repo/self.request['handoff']['path']).read_bytes())
        self.assertEqual(report['sources'],self.original['sourceBindings'])
        self.assertEqual(delivery['reviewProofCorrections'][0]['oldEvidence'],[self.raw])
        reads=[]
        def read(reference):
            reads.append(reference);stories._ref(self.repo,reference,product=True)
            return (self.repo/reference['path']).read_bytes()
        read_handoff(self.repo,delivery,self.original,self.request['handoff'],self.original['sourceBindings'],read,eligible=True)
        self.assertEqual(reads[0],self.request['handoff'])
        self.assertIn(dict(path='.aim/baselines/reviewed-app.py',sha256=self.binding['sha256']),reads)
        self.assertNotIn(self.binding,reads)
        self.mutate('validate',dict(deliveryId='DI-1',evidence=[self.evidence]))
        self.assertEqual(self.document['deliveries'][0]['status'],'validation')
        self.assertEqual(self.document['orchestration'],self.original_campaign)

    def test_changed_or_missing_preserved_input_rejects_actual_repair_atomically(self):
        self.relocated_incident()
        self.baseline.write_text('Different preserved source, never an approved input.')
        self.reject(self.request,'Evidence changed|Source')
        self.baseline.unlink()
        self.reject(self.request,'safely read|missing|Evidence')
        self.baseline.write_bytes(self.baseline_bytes)
        self.repair()

    def test_baseline_never_retargets_handoff_sources_or_waives_changed_final_product(self):
        self.relocated_incident()
        wrong=json.loads((self.repo/self.request['handoff']['path']).read_bytes())
        wrong['sources']=[dict(path='.aim/baselines/reviewed-app.py',sha256=self.binding['sha256'])]
        self.reject({**self.request,'handoff':stories.save_review_record(self.repo,wrong)},'scope and sources')
        self.repair()
        final=self.document['deliveries'][0]['activityReceipts'][-1]
        final_handoff=self.handoff(activityId='integrate-review',reviewer=dict(id='final-reviewer',session='final-reviewer'))
        request=dict(deliveryId='DI-1',activityId='integrate-review',attempt=1,receiptSha256=digest(final),
            handoff=final_handoff,coordinatorSession='native-coordinator',reason='An unchanged final product would be required.')
        (self.repo/'app.py').write_text('A later changed final product; saved old read inputs do not cover it.\n')
        self.reject(request,'Evidence changed|Source')


if __name__=='__main__':unittest.main()
