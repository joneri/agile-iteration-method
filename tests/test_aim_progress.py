"""Consequential product/resource feedback from committed evidence, not phases."""
import base64
import copy
import hashlib
import json
import unittest

import test_aim_stories as fixture
import test_aim_orchestration_runtime as native
from aim_quality.orchestration import construct_default_graph
from aim_quality.orchestration_runtime import prepare_plan
from aim_quality.progress import project
from aim_quality.review_proof import digest


def receipt(number, action, at):
    return dict(version=1,operationId='op-'+str(number),requestSha256='a'*64,contextSha256='b'*64,
        action=action,deliveryId='DI-CORE',beforeRevision=number,afterRevision=number+1,at=at)


def core_document():
    payload=b'An actual retained core candidate.\n';sha=hashlib.sha256(payload).hexdigest()
    checkpoint=dict(version=1,activityId='implement',attempt=1,startSha256='c'*64,scopeSha256='d'*64,
        sourceRequestSha256='e'*64,sourceBindings=[dict(path='app.py',sha256=sha)],
        snapshot=dict(kind='inline',files=[dict(path='app.py',sha256=sha,contentBase64=base64.b64encode(payload).decode())]),
        evidence=[dict(path='.aim/evidence/core.txt',sha256='f'*64)],previousCheckpointSha256=None,response=None,
        at='2026-12-11T10:00:00Z')
    review=dict(version=1,checkpointSha256=digest(checkpoint),
        report=dict(path='.aim/review-'+'1'*64+'.json',sha256='1'*64),
        reviewerSession='separate-reviewer',eligible=True,at='2026-12-11T10:01:00Z')
    delivery=dict(id='DI-CORE',status='in_progress',coreCheckpoints=[checkpoint],coreReviews=[review],coreExpansions=[])
    return dict(revision=20,deliveries=[delivery],continuationReceipts=[])


class ProgressProjectionTests(unittest.TestCase):
    def test_source_edit_phase_and_unreviewed_candidate_are_not_product_progress(self):
        doc=core_document();delivery=doc['deliveries'][0]
        delivery['coreReviews']=[];delivery.update(status='acceptance',productBindings=[dict(path='app.py',sha256='0'*64)])
        before=copy.deepcopy(doc);result=project(doc)
        self.assertIsNone(result['productProgress']['latestCoreCheckpoint'])
        self.assertFalse(result['productProgress']['sourceEditsAndPhaseChangesProveProgress'])
        self.assertFalse(result['productProgress']['acceptanceInferred'])
        self.assertIsNone(result['resources']['knownTotals'])
        self.assertEqual(result['resources']['unobservedHostUse'],'unknown')
        self.assertEqual(result['administration']['rejectedOrUnobservedCommands'],'unknown')
        self.assertEqual(doc,before)

    def test_only_exact_passed_checkpoint_counts_and_expansion_is_not_new_product_proof(self):
        doc=core_document();d=doc['deliveries'][0];review=d['coreReviews'][0]
        first=project(doc)['productProgress']['latestCoreCheckpoint']
        d['coreExpansions']=[dict(version=1,checkpointSha256=review['checkpointSha256'],reviewSha256=digest(review),
            startSha256=d['coreCheckpoints'][0]['startSha256'],at='2026-12-11T10:02:00Z')]
        d['status']='review';expanded=project(doc)['productProgress']['latestCoreCheckpoint']
        self.assertTrue(expanded['expanded']);self.assertEqual(expanded['at'],first['at'])
        self.assertEqual(expanded['checkpointSha256'],first['checkpointSha256'])
        d['coreReviews'][0]['checkpointSha256']='0'*64
        self.assertIsNone(project(doc)['productProgress']['latestCoreCheckpoint'])
        d['coreReviews'][0]=review={**review,'checkpointSha256':digest(d['coreCheckpoints'][0]),'eligible':False}
        result=project(doc)['productProgress']
        self.assertIsNone(result['latestCoreCheckpoint']);self.assertFalse(result['latestCoreAssessments'][0]['eligible'])

    def test_repeated_committed_bookkeeping_gives_next_action_without_new_authority(self):
        doc=core_document();doc['continuationReceipts']=[
            receipt(1,'repair-review','2026-12-11T09:59:00Z'),
            receipt(2,'repair-review','2026-12-11T10:03:00Z'),
            receipt(3,'repair-review','2026-12-11T10:04:00Z'),
            receipt(4,'activity','2026-12-11T10:05:00Z')]
        checked=dict(operation='core-checkpoint',requestTemplate={'deliveryId':'DI-CORE','attempt':1})
        before=copy.deepcopy(doc);result=project(doc,next_action=checked);admin=result['administration']
        self.assertEqual(admin['committedSinceCheckpoint'],3)
        self.assertEqual(admin['administrativeStreak'],2)
        self.assertTrue(admin['repetitionObserved']);self.assertEqual(admin['repeatedActions'],['repair-review'])
        self.assertEqual(result['recommendation']['nextAction'],checked)
        self.assertFalse(result['recommendation']['authorityGranted'])
        self.assertIn('supported repair',result['recommendation']['why'])
        self.assertEqual(admin['rejectedOrUnobservedCommands'],'unknown');self.assertEqual(doc,before)
        result['recommendation']['nextAction']['requestTemplate']['attempt']=99
        self.assertEqual(checked['requestTemplate']['attempt'],1)

    def test_same_time_ambiguous_administration_is_unknown_not_zero(self):
        doc=core_document();doc['continuationReceipts']=[receipt(1,'repair-review','2026-12-11T10:01:00Z')]
        result=project(doc)['administration']
        self.assertIsNone(result['committedSinceCheckpoint']);self.assertIsNone(result['administrativeStreak'])
        self.assertEqual(result['sameTimeOrderingUnknown'],1)
        self.assertFalse(result['repetitionObserved'])


class NativeProgressProjectionTests(unittest.TestCase):
    setUp=fixture.StoryDeliveryTests.setUp
    artifact=fixture.StoryDeliveryTests.artifact
    mutate=fixture.StoryDeliveryTests.mutate
    authority=fixture.StoryDeliveryTests.authority
    native_plan=native.NativeRuntimeTests.native_plan
    activate=native.NativeRuntimeTests.activate
    start=native.NativeRuntimeTests.start
    finish=native.NativeRuntimeTests.finish
    observe=native.NativeRuntimeTests.observe

    def baseline(self, **extra):
        self.observe('baseline',0,'native-coordinator',baselineId='usable-source',comparisonKey='recovery',
            metric='success',direction='higher',value=0,usable=True,**extra)

    def test_actual_comparable_native_progress_and_known_partial_resources(self):
        self.native_plan();self.baseline(resourceDelta={'tokens':10,'elapsedSeconds':None})
        self.start();self.finish()
        self.observe('integrated_progress',1,'worker-a',activityId='implement',baselineId='usable-source',
            comparisonKey='recovery',metric='success',direction='higher',value=1,resourceDelta={'tokens':5})
        self.document['continuationReceipts']=[receipt(1,'repair-review','2026-12-11T10:01:00Z')]
        before=copy.deepcopy(self.document);result=project(self.document)
        progress=result['productProgress']['nativeIntegratedProgress']
        self.assertEqual(len(progress),1);self.assertEqual(progress[0]['measurement']['value'],1)
        self.assertEqual(progress[0]['deliveryId'],'DI-1');self.assertIsNone(progress[0]['at'])
        self.assertEqual(result['resources']['knownTotals']['tokens'],15)
        self.assertIn('elapsedSeconds',result['resources']['perCampaign'][0]['unknownUnits'])
        self.assertEqual(result['resources']['unobservedHostUse'],'unknown')
        self.assertIsNone(result['administration']['committedSinceCheckpoint'])
        self.assertTrue(result['administration']['checkpointOrderingUnknown']);self.assertEqual(self.document,before)

    def test_component_pass_or_incomparable_integrated_number_cannot_fake_progress(self):
        self.native_plan();self.baseline();self.start();self.finish()
        self.observe('component_pass',1,'worker-a',activityId='implement')
        self.observe('integrated_progress',1,'worker-a',activityId='implement',baselineId='unknown-baseline',
            comparisonKey='recovery',metric='success',direction='higher',value=999)
        result=project(self.document)
        self.assertEqual(result['productProgress']['nativeIntegratedProgress'],[])
        self.assertIsNone(result['productProgress']['latestCoreCheckpoint'])

    def test_lower_is_better_and_old_comparison_cannot_replace_actual_improvement(self):
        self.native_plan()
        self.observe('baseline',0,'native-coordinator',baselineId='measured-source',comparisonKey='recovery',
            metric='latency',direction='lower',value=100,usable=True)
        self.start();self.finish()
        self.observe('integrated_progress',1,'worker-a',activityId='implement',baselineId='measured-source',
            comparisonKey='recovery',metric='latency',direction='lower',value=90)
        self.observe('baseline',1,'worker-a',activityId='implement',baselineId='new-source',comparisonKey='recovery',
            metric='latency',direction='lower',value=70,usable=True)
        self.observe('integrated_progress',1,'worker-a',activityId='implement',baselineId='measured-source',
            comparisonKey='recovery',metric='latency',direction='lower',value=89)
        checkpoint=project(self.document)['productProgress']['nativeIntegratedProgress'][0]
        self.assertEqual(checkpoint['measurement']['value'],90)
        self.assertEqual(checkpoint['measurement']['baselineId'],'measured-source')

    def test_existing_native_exhaustion_remains_a_consequence_without_new_allowance(self):
        self.native_plan(budget=1);self.start();self.finish();before=copy.deepcopy(self.document)
        result=project(self.document)
        self.assertTrue(result['recommendation']['nativeConsequences'][0]['budgetExhausted'])
        self.assertEqual(result['recommendation']['action'],'request_owner_choice')
        self.assertEqual(result['resources']['knownTotals'],{})
        self.assertIn('tokens',result['resources']['perCampaign'][0]['unknownUnits'])
        repair=dict(operation='repair-review',requestTemplate={'deliveryId':'DI-1'})
        feedback=project(self.document,next_action=repair)
        self.assertEqual(feedback['recommendation']['nextAction'],repair)
        self.assertTrue(feedback['recommendation']['nativeConsequences'][0]['budgetExhausted'])
        self.assertNotIn('owner',feedback['recommendation']['why'])
        correction=dict(operation='core-checkpoint',reason='Correct the actual core within the same running writer attempt.')
        self.assertEqual(project(self.document,next_action=correction)['recommendation']['why'],correction['reason'])
        self.assertEqual(self.document,before)

    def test_retained_deferred_or_historical_exhaustion_does_not_block_separate_active_outcome(self):
        self.native_plan(budget=1);self.start();self.finish()
        # A projection-only composite snapshot: retained old campaign history
        # plus a separately authorized current plan. This fixture does not
        # exercise or bypass execution-focus/approval gates.
        document=copy.deepcopy(self.document)
        old=document['orchestration']['campaigns'][0];old['ownerChoicePending']=True
        current=copy.deepcopy(old);current.update(outcomeId='INT-CURRENT',observations=[],attempts=[],decisions=[])
        current.pop('ownerChoicePending')
        current['campaign'].update(outcomeId='INT-CURRENT',observations=[],attemptBudget=3)
        document['orchestration']['campaigns'].append(current)
        document['deliveries'].append(dict(id='DI-CURRENT',status='in_progress',
            executionPlan={'orchestration':{'outcomes':[dict(id='INT-CURRENT')]}}))
        document['deliveries'][0]['status']='acceptance'
        document['deliveryDeferrals']=[dict(deliveryId='DI-1',action='defer')]
        for historical in [False,True]:
            with self.subTest(historical=historical):
                if historical:
                    document['deliveries'][0]['status']='accepted';document['deliveryDeferrals']=[]
                before=copy.deepcopy(document);result=project(document)
                self.assertEqual(result['recommendation']['action'],'continue_supported_work')
                self.assertNotIn('owner choice',result['recommendation']['why'])
                consequences={c['outcomeId']:c for c in result['recommendation']['nativeConsequences']}
                self.assertTrue(consequences['INT-ACCESS']['budgetExhausted'])
                self.assertFalse(consequences['INT-ACCESS']['executionActive'])
                self.assertTrue(consequences['INT-CURRENT']['executionActive'])
                self.assertEqual(len(result['resources']['perCampaign']),2)
                self.assertEqual(document,before)

    def test_shared_multi_outcome_host_resources_are_not_summed_twice(self):
        self.request['intents'].append(dict(id='INT-SUPPORT',statement='Support explains recovery state.'))
        self.request['epics'][1]['intentId']='INT-SUPPORT';self.mutate('import',self.request)
        graph=construct_default_graph('cohesive_delivery',
            [dict(id=i['id'],requirement=i['statement'],paths=['app.py']) for i in self.document['intents']],
            dict(session='native-coordinator',capability=dict(id='aim-native-orchestrator',version='4.8.0'),
                permittedDecisions=['continue_bounded','request_owner_choice']),
            dict(delegationAllowed=False,maxWorkers=1,checkpointAttemptBudget=3))
        self.mutate('plan',dict(id='DI-1',title='Shared original work',goal='Retain buyer and support outcomes.',
            storyIds=['US-BUYER','US-AGENT'],planEvidence=[self.plan_evidence],
            executionPlan=prepare_plan(graph,{'US-BUYER':['INT-ACCESS'],'US-AGENT':['INT-SUPPORT']})))
        self.mutate('approve',dict(deliveryId='DI-1',authority=self.authority(self.document['deliveries'][0]['scopeSha256'])))
        self.activate()
        # Two actual campaign observations may attribute the same host work;
        # there is no globally unique resource-event identifier to deduplicate.
        for outcome in ['INT-ACCESS','INT-SUPPORT']:
            observation=dict(outcomeId=outcome,kind='baseline',session='native-coordinator',attempt=0,
                baselineId='shared-host-baseline',comparisonKey='recovery',metric='success',direction='higher',
                value=0,usable=True,resourceDelta={'tokens':7})
            sources=[self.binding]
            report=dict(orchestrationObservationVersion=1,deliveryId='DI-1',scopeSha256=self.document['deliveries'][0]['scopeSha256'],
                sourceBindingsSha256=digest(sources),observation=observation)
            ref=self.artifact(outcome+'-actual-host-report.json',json.dumps(report))
            self.mutate('orchestrate',dict(deliveryId='DI-1',action='observe',coordinatorSession='native-coordinator',
                outcomeId=outcome,observation=observation,evidence=[ref],sourcePaths=['app.py']))
        result=project(self.document)['resources']
        self.assertEqual([r['knownTotals']['tokens'] for r in result['perCampaign']],[7,7])
        self.assertIsNone(result['knownTotals']);self.assertEqual(result['aggregation'],'per_campaign_overlap_unknown')


if __name__=='__main__':unittest.main()
