"""Quiescent owner decisions survive continued independent product work."""
import copy
import hashlib
import json
import subprocess
import sys
import unittest

import test_aim_stories as fixture
import aim_stories as s
from aim_quality.deferral import context, digest
from aim_quality.continuation import prepare
from aim_quality.source_request import publish


class DeferralTests(unittest.TestCase):
    setUp = fixture.StoryDeliveryTests.setUp
    artifact = fixture.StoryDeliveryTests.artifact
    mutate = fixture.StoryDeliveryTests.mutate
    authority = fixture.StoryDeliveryTests.authority
    plan = fixture.StoryDeliveryTests.plan
    approve = fixture.StoryDeliveryTests.approve
    ready_for_acceptance = fixture.StoryDeliveryTests.ready_for_acceptance
    criterion_evidence = fixture.StoryDeliveryTests.criterion_evidence

    def request_ref(self):
        return publish(self.repo,dict(version=1,
            request=dict(kind='user',threadId='fixture-owner',messageId='M1',text='Continue independently requested work; preserve the pending decision.'),
            references=[],decisiveOutcomes=[dict(id='OUT-NEXT',text='A separately authorized next outcome works.')],nonGoals=[]))

    def focus(self, action='defer', **extra):
        d=self.document['deliveries'][0]
        ref=self.request_ref();c=context(self.document,d,action,ref)
        authority=self.artifact('focus-owner.md','Synthetic actual human request authorizes deferral/resumption only; no old acceptance or resource renewal.')
        request=dict(deliveryId=d['id'],action=action,originalRequest=ref,contextSha256=digest(c),
            reason='Preserve pending ownership while continuing the separately requested outcome.',authority=self.authority(digest(c),authority),**extra)
        return request

    def reject(self, request, pattern, command='execution-focus'):
        before=(self.repo/s.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,pattern):s.execute(self.repo,command,request,self.token)
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)

    def new_scope(self):
        criteria=[dict(id='AC-NEXT',text='The new independent outcome is complete.')]
        self.mutate('import',dict(intents=[dict(id='INT-NEXT',statement='Deliver a distinct newly requested outcome.')],
            epics=[dict(id='EPIC-NEXT',intentId='INT-NEXT',title='Next outcome',outcome='Independent result',acceptanceCriteria=criteria)],
            stories=[dict(id='US-NEXT',epicId='EPIC-NEXT',title='Obtain next result',persona='Owner',need='Use the new result',
                benefit='Continue useful work',priority=1,status='ready',acceptanceCriteria=criteria)]))
        return self.mutate('plan',dict(id='DI-NEXT',title='New requested delivery',goal='Deliver the independent result',
            storyIds=['US-NEXT'],planEvidence=[self.plan_evidence]))

    def test_compact_continue_keeps_deferred_target_on_replay_after_new_plan(self):
        self.ready_for_acceptance()
        body = self.focus()
        selection = {"nextRequest": body["originalRequest"]}
        preview = prepare(self.repo, self.document, self.token, selection, graph=lambda _: None)
        request = dict(operationId="defer-once", contextSha256=preview["contextSha256"],
                       input=body, selection=selection)
        command = [sys.executable, s.__file__, "--repo", str(self.repo), "continue",
                   "--compact", "--expected-sha256", self.token]

        def submit():
            response = subprocess.run(command, input=json.dumps(request), text=True, capture_output=True)
            self.assertEqual(response.returncode, 0, response.stderr)
            receipt = json.loads(response.stdout)
            self.assertEqual([d["id"] for d in receipt["document"]["deliveries"]], ["DI-1"])
            return receipt

        first = submit()
        self.assertFalse(first["idempotent"])
        self.document, self.token = s.load(self.repo)
        self.new_scope()
        before = (self.repo / s.FILE).read_bytes()
        replay = submit()
        self.assertTrue(replay["idempotent"])
        self.assertEqual(replay["continuation"], first["continuation"])
        self.assertEqual(replay["nextStep"][0]["deliveryId"], "DI-NEXT")
        self.assertEqual(replay["storeSha256"], self.token)
        self.assertEqual((self.repo / s.FILE).read_bytes(), before)

    def test_deferral_preserves_owner_candidate_and_allows_next_real_scope(self):
        self.ready_for_acceptance();old=copy.deepcopy(self.document['deliveries'][0])
        # A later workspace edit must not fabricate or refresh the old candidate.
        (self.repo/'app.py').write_text('Later independently authorized product work.\n')
        request=self.focus();result=self.mutate('execution-focus',request)
        self.assertEqual(result['document']['deliveries'][0],old)
        self.assertNotIn('acceptance',self.document['deliveries'][0])
        self.assertEqual(result['deferredDeliveries'][0]['currentReadiness'],'not_asserted')
        self.assertIsNone(result['deferredDeliveries'][0]['candidate'])
        self.new_scope()
        self.assertEqual(self.document['deliveries'][0],old)
        board=s.project_story_board(self.repo)
        self.assertTrue(board['valid'],board['issues'])
        self.assertEqual(board['executionGraph']['deliveryId'],'DI-NEXT')
        self.assertTrue(board['deliveries'][0]['executionDeferred'])
        pending=[x for x in board['stories'] if x['id']=='US-BUYER'][0]
        self.assertEqual(pending['status'],'acceptance')
        self.assertTrue(pending['waitingForOwner'])
        old_handoff=next(h for h in board['ownerHandoffs'] if h['deliveryId']=='DI-1')
        self.assertFalse(old_handoff['ready']);self.assertTrue(old_handoff['executionDeferred'])
        self.assertEqual(old_handoff['currentReadiness'],'not_asserted')

    def test_unknown_outcome_retry_is_idempotent_and_does_not_regrant_work(self):
        self.ready_for_acceptance();request=self.focus();self.mutate('execution-focus',request)
        before=(self.repo/s.FILE).read_bytes();revision=self.document['revision']
        result=self.mutate('execution-focus',request)
        self.assertTrue(result['idempotent']);self.assertEqual(self.document['revision'],revision)
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)

    def test_deferred_candidate_cannot_be_accepted_or_gain_resources(self):
        self.ready_for_acceptance();self.mutate('execution-focus',self.focus())
        for cmd in ('accept','orchestrate','model-budget','repair-review','cancel'):
            self.reject(dict(deliveryId='DI-1'),'deferred',cmd)

    def test_wrong_authority_or_active_product_cannot_defer(self):
        self.approve();self.reject(self.focus(),'owner-waiting')
        request=self.focus();request['authority']=None
        self.reject(request,'human authority')

    def test_resume_alongside_active_work_still_requires_fresh_candidate(self):
        self.ready_for_acceptance();self.mutate('execution-focus',self.focus())
        self.new_scope()
        sibling = copy.deepcopy(self.document['deliveries'][-1])
        request=self.focus('resume');self.mutate('execution-focus',request)
        self.assertEqual(self.document['deliveries'][-1], sibling)
        self.assertEqual([e['action'] for e in self.document['deliveryDeferrals']], ['defer','resume'])
        self.assertEqual(self.document['deliveries'][0]['status'],'acceptance')
        self.mutate('execution-focus',self.focus())
        (self.repo/'app.py').write_text('Current candidate differs.\n')
        self.reject(self.focus('resume'),'Evidence changed|Source changed')
        self.mutate('execution-focus',self.focus('resume_rework'))
        self.assertEqual(self.document['deliveries'][0]['status'],'in_progress')
        self.assertNotIn('acceptance',self.document['deliveries'][0])

    def test_normal_continuation_resumes_changed_candidate_directly_into_rework(self):
        from aim_quality.continuation import prepare
        self.ready_for_acceptance();self.mutate('execution-focus',self.focus())
        original_resources=copy.deepcopy(self.document.get('orchestration'))
        (self.repo/'app.py').write_text('Later product; restore through explicit rework.')
        selection=dict(deliveryId='DI-1',nextRequest=self.request_ref())
        c=prepare(self.repo,self.document,self.token,selection,graph=lambda identifier:None)
        self.assertEqual(c['nextAction']['requestTemplate']['action'],'resume_rework')
        result=self.mutate('continue',dict(operationId='safe-resume-changed-candidate',contextSha256=c['contextSha256'],
            selection=selection,input=self.focus('resume_rework')))
        self.assertEqual(self.document['deliveries'][0]['status'],'in_progress')
        self.assertNotIn('acceptance',self.document['deliveries'][0])
        self.assertEqual(self.document.get('orchestration'),original_resources)

    def test_corrupted_original_evidence_is_not_waived_by_deferral(self):
        self.ready_for_acceptance();request=self.focus()
        (self.repo/self.evidence['path']).write_text('Changed independent proof.')
        self.reject(request,'Evidence changed')

    def test_deferred_native_candidate_retains_effective_activity_proof_integrity(self):
        from test_aim_review_proof import ReviewProofTests
        c=ReviewProofTests();c.setUp();self.addCleanup(c.doCleanups);c.prepare()
        c.mutate('activity',dict(deliveryId='DI-1',activityId='integrate-review',status='completed',
            session='reviewer-session',attempt=1,sourcePaths=['app.py'],evidence=[c.evidence]))
        c.mutate('review',dict(deliveryId='DI-1',sourcePaths=['app.py']))
        c.mutate('validate',dict(deliveryId='DI-1',evidence=[c.evidence]))
        c.mutate('acceptance',dict(deliveryId='DI-1',evidence=[c.evidence],
            criteria=[dict(storyId='US-BUYER',criterionId='AC-1',evidence=[c.evidence])]))
        original=copy.deepcopy(c.document['deliveries'][0])
        c.request_ref=lambda:DeferralTests.request_ref(c)
        c.mutate('execution-focus',DeferralTests.focus(c))
        self.assertEqual(original,c.document['deliveries'][0])
        (c.repo/'app.py').write_text('Later product; historical candidate stays historical.')
        s.load(c.repo)  # Current-source freshness is deliberately not asserted.
        handoff=original['activityReceipts'][-1]['evidence'][0]
        (c.repo/handoff['path']).write_text('Corrupted immutable historical review.')
        with self.assertRaisesRegex(ValueError,'Evidence changed'):s.load(c.repo)

    def test_actual_cli_context_does_not_mutate_native_ledger(self):
        self.ready_for_acceptance();before=(self.repo/s.FILE).read_bytes()
        request={k:v for k,v in self.focus().items() if k in ('deliveryId','action','originalRequest')}
        result=subprocess.run([sys.executable,str(fixture.ROOT/'scripts/aim_stories.py'),'--repo',str(self.repo),
            'execution-focus-context'],input=json.dumps(request),text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['storeSha256'],self.token)
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)


if __name__=='__main__':unittest.main()
