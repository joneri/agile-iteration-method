"""Current plans keep the real request and default to early independent review."""
import copy
import unittest
import test_aim_stories as fixture
import aim_stories as s
from aim_quality.source_request import publish
from aim_quality.orchestration import construct_default_graph
from aim_quality.orchestration_runtime import prepare_plan

class CurrentWorkflowTests(unittest.TestCase):
    setUp=fixture.StoryDeliveryTests.setUp
    artifact=fixture.StoryDeliveryTests.artifact
    mutate=fixture.StoryDeliveryTests.mutate
    authority=fixture.StoryDeliveryTests.authority

    def current_plan(self, **extra):
        source=dict(version=1,request=dict(kind='user',threadId='synthetic-owner',messageId='M1',text='Recover the order and explain its state.'),
            references=[],decisiveOutcomes=[dict(id='OUT-RECOVER',text='Buyer recovers and agent explains state.')],nonGoals=[])
        ref=publish(self.repo,source)
        g=construct_default_graph('cohesive_delivery',
            [dict(id='INT-ACCESS',requirement=self.document['intents'][0]['statement'],paths=['app.py'])],
            dict(session='coordinator',capability=dict(id='aim-native-orchestrator',version='4.9.0'),permittedDecisions=['continue_bounded']),
            dict(delegationAllowed=False,maxWorkers=1,checkpointAttemptBudget=2))
        plan=dict(id='DI-1',title='Recovery',goal='Recover and explain the actual order.',storyIds=['US-BUYER','US-AGENT'],
            planEvidence=[self.plan_evidence],protocol='4.9',executionPlan=prepare_plan(g,{'US-BUYER':['INT-ACCESS'],'US-AGENT':['INT-ACCESS']}),
            requestContext=dict(sourceRequest=ref,outcomeCriteria={'OUT-RECOVER':['US-BUYER/AC-1','US-AGENT/AC-1']}))
        plan.update(extra)
        return self.mutate('plan',plan)

    def test_normal_new_plan_requires_real_original_context(self):
        # Fixture supplies only legacy quality boilerplate; explicitly choose
        # the ordinary current protocol to exercise the actual default guard.
        before=(self.repo/s.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,'requestContext'):
            self.mutate('plan',dict(id='DI-1',title='Missing source',goal='Restore real request',storyIds=['US-BUYER'],planEvidence=[self.plan_evidence],protocol='4.9'))
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)

    def test_current_scope_preserves_request_and_defaults_material_core_review(self):
        self.current_plan();d=self.document['deliveries'][0]
        self.assertEqual(d['workflow'],dict(version=1,coreReviewRequired=True))
        self.assertIn('requestContext',s._scope(d))
        before=copy.deepcopy(d);d['requestContext']['outcomeCriteria']['OUT-RECOVER'].pop()
        self.assertNotEqual(s.digest(s._scope(d)),before['scopeSha256'])

    def test_dropped_original_outcome_rejects_before_scope_is_frozen(self):
        from aim_quality.source_request import publish
        ref=publish(self.repo,dict(version=1,request=dict(kind='user',threadId='owner',messageId='M2',text='Recover, explain, and retain an audit trail.'),
            references=[],decisiveOutcomes=[dict(id='OUT-RECOVER',text='Recover'),dict(id='OUT-AUDIT',text='Keep audit trail')],nonGoals=[]))
        before=(self.repo/s.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,'Every original decisive outcome'):
            self.current_plan(requestContext=dict(sourceRequest=ref,outcomeCriteria={'OUT-RECOVER':['US-BUYER/AC-1','US-AGENT/AC-1']}))
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)
