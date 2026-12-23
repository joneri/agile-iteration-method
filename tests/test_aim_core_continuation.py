"""Core review order, historical baselines and idempotent public continuation."""
import copy
import hashlib
import json
import subprocess
import sys
import unittest
from unittest.mock import patch
import test_aim_stories as fixture
import test_aim_current_workflow as current
import aim_stories as s
from aim_quality import source_request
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
        report=format_report(self.repo,d,dict(deliveryId='DI-1',activityId='implement',attempt=c['attempt'],checkpointSha256=s.digest(c),
            implementers=[dict(id='author',session='actual-author')],reviewer=dict(id='reviewer',session=reviewer),
            findings=[dict(id='F-OMITTED',severity='material',status='open',description='Core cannot recover the order.')] if negative else [],
            outcomeAssessment=dict(status='gap' if negative else 'met',summary='Independent actual core behavior assessment.')))
        ref=s.save_review_record(self.repo,report)
        return self.go('review-'+str(self.document['revision']),dict(report=ref))

    def reject(self,command,body,pattern):
        before=(self.repo/s.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,pattern):s.execute(self.repo,command,body,self.token)
        self.assertEqual((self.repo/s.FILE).read_bytes(),before)

    def test_later_first_use_does_not_block_an_unrelated_core(self):
        self.review_options = {"coldStart": "QC-EXPORT"}
        self.delivery_checks = [dict(id="QC-EXPORT", criteria=["US-BUYER/AC-1"], kind="journey",
            stage="delivery", workload="new account", environment="browser",
            method="download and open CSV", expected={"rows": 2}, goalIds=[])]
        self.active()
        self.checkpoint()
        self.review()
        self.go("expand", {})
        self.assertEqual(s.review_requirements(self.document["deliveries"][0], self.repo)["coldStart"], "QC-EXPORT")

    def test_integrated_first_use_is_only_due_for_the_final_reviewer(self):
        self.review_options = {"coldStart": "QC-JOURNEY"}
        self.active()
        self.checkpoint()
        self.review()
        self.go("expand", {})
        graph = s.project_graph(self.repo, self.document, self.token, "DI-1")
        final = next(a for a in graph["activities"] if a["kind"] == "review")
        self.assertEqual(final["assignment"]["coldStart"], "QC-JOURNEY")
        self.go("complete", dict(sourcePaths=["app.py"], evidence=[self.evidence]))
        self.go("start-review", dict(session="final-independent-reviewer", actionKey="review-first-use"))
        request = dict(deliveryId="DI-1", activityId="integrate-review", attempt=1,
                       implementer=dict(id="author", session="actual-author"), reviewMode="independent",
                       reviewer=dict(id="reviewer", session="final-independent-reviewer"),
                       finalized=True, sourcePaths=["app.py"], findings=[],
                       outcomeAssessment=dict(status="met", summary="Entry verified."))
        with self.assertRaisesRegex(ValueError, "coldStart"):
            s.review_record(self.repo, request, self.token, handoff=True)
        request["outcomeAssessment"]["coldStart"] = dict(
            entry="QC-JOURNEY", observer=dict(id="visitor", session="empty-account"),
            isolated=True, firstAction="Opened the provided receipt", observed="Recovered order 27",
            missing=[], completed=True)
        record = s.review_record(self.repo, request, self.token, handoff=True)
        ref = s.save_review_record(self.repo, record)
        result = s.execute(self.repo, "activity", dict(deliveryId="DI-1", activityId="integrate-review",
            status="completed", session="final-independent-reviewer", attempt=1,
            sourcePaths=["app.py"], evidence=[ref]), self.token)
        self.assertEqual(result["document"]["deliveries"][0]["activityReceipts"][-1]["status"], "completed")

    def test_handoff_matches_actor_checkpoint_and_actual_attempt(self):
        self.active()
        self.assertEqual(self.next()["context"]["assignment"]["actionKey"], "core")
        checkpoint = self.checkpoint()
        handoff = self.next()["context"]["assignment"]
        self.assertEqual(handoff["role"], "reviewer")
        self.assertEqual(handoff["activityId"], "implement")
        self.assertEqual(handoff["attempt"], 1)
        self.assertIn("read-only", handoff["boundary"])
        self.assertEqual(handoff["sourceBindings"], checkpoint["sourceBindings"])
        self.assertEqual(handoff["evidence"], checkpoint["evidence"])
        self.assertNotIn("snapshot", handoff)
        self.review()
        self.go("expand", {})
        self.assertEqual(self.next()["context"]["assignment"]["stage"], "expansion")
        self.mutate("activity", dict(deliveryId="DI-1", activityId="implement", status="failed",
                                     session="actual-author", attempt=1, reason="Interrupted."))
        retry = self.next()["context"]["assignment"]
        self.assertEqual(retry["stage"], "usable_core")
        self.assertIn("core-checkpoint", retry["boundary"])
        self.assertEqual(retry["role"], "dev")

    def test_continuation_optional_selection_and_out_of_digest_advice(self):
        self.active()
        self.checkpoint()
        command = [sys.executable, "-B", s.__file__, "--repo", str(self.repo), "continuation-context", "--compact"]
        for payload in ("", "{}", "  "):
            proc = subprocess.run(command, input=payload, text=True, capture_output=True, timeout=10)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            reply = json.loads(proc.stdout)
            self.assertEqual(reply["contextSha256"], self.next()["contextSha256"])
            self.assertEqual(list(reply["advice"]["checks"]), ["reviewer"])
            self.assertNotIn("advice", reply["context"])
        for invalid in ("{", "null", "[]"):
            proc = subprocess.run(command, input=invalid, text=True, capture_output=True, timeout=10)
            self.assertNotEqual(proc.returncode, 0, invalid)

    def test_one_verified_request_per_projection_with_independent_assignments(self):
        self.active()
        graphs = []

        def project(identifier):
            graphs.append(s.project_graph(self.repo, self.document, self.token, identifier))
            return graphs[-1]

        with patch.object(source_request, "read_evidence", wraps=source_request.read_evidence) as read:
            preview = prepare(self.repo, self.document, self.token, {}, graph=project)
            self.assertEqual(read.call_count, 1)
            first, second = graphs[0]["activities"][:2]
            first["assignment"]["originalRequest"]["request"]["text"] = "changed"
            original = preview["context"]["originalRequest"]
            self.assertIn("Recover the order", original["request"]["text"])
            self.assertEqual(second["assignment"]["originalRequest"], original)
            first["assignment"]["campaigns"][0]["recommendation"]["action"] = "changed"
            self.assertNotEqual(second["assignment"]["campaigns"][0]["recommendation"]["action"], "changed")
            ref = self.document["deliveries"][0]["requestContext"]["sourceRequest"]
            (self.repo / ref["path"]).write_text("{}")
            with self.assertRaisesRegex(ValueError, "Original source request changed"):
                self.next()
            self.assertEqual(read.call_count, 2)

    def test_brief_graph_avoids_assignment_construction_and_checks_the_same_inputs(self):
        self.active()
        request = dict(deliveryId="DI-1", activityId="implement", status="failed",
                       session="actual-author", attempt=1, reason="The editor stopped.")
        path = self.repo / s.FILE
        before = path.read_bytes()
        ref = self.document["deliveries"][0]["requestContext"]["sourceRequest"]
        source = self.repo / ref["path"]
        original = source.read_bytes()
        with patch("aim_quality.graph._assignment", side_effect=AssertionError("unused assignment")):
            source.write_text("{}")
            with self.assertRaisesRegex(ValueError, "source request changed|Evidence changed"):
                s.execute(self.repo, "activity", request, self.token, brief_graph=True)
            self.assertEqual(path.read_bytes(), before)
            source.write_bytes(original)
            result = s.execute(self.repo, "activity", request, self.token, brief_graph=True)
            self.assertEqual(result["executionGraph"]["retryIds"], ["implement"])

    def test_activity_receipt_keeps_failure_and_retry_without_repeating_assignments(self):
        self.active()
        payload = dict(deliveryId="DI-1", activityId="implement", status="failed",
                       session="actual-author", attempt=1, reason="Storage refused the change.")
        command = [sys.executable, s.__file__, "--repo", str(self.repo), "activity",
                   "--receipt", "--expected-sha256", self.token]
        response = subprocess.run(command, input=json.dumps(payload), text=True, capture_output=True)
        self.assertEqual(response.returncode, 0, response.stderr)
        receipt = json.loads(response.stdout)
        document, token = s.load(self.repo)
        full = s.project_graph(self.repo, document, token, "DI-1")
        graph = receipt["executionGraph"]
        self.assertEqual(receipt["storeSha256"], token)
        for key in ("deliveryId", "scopeSha256", "blockers", "recommendedIds", "retryIds", "runningIds",
                    "identityVerified", "reviewIdentityVerified", "speedupVerified"):
            self.assertEqual(graph[key], full[key])
        self.assertEqual(graph["recommendedIds"], ["implement"])
        failed = next(a for a in graph["activities"] if a["id"] == "implement")
        self.assertEqual((failed["attempt"], failed["status"]), (1, "failed"))
        self.assertIn(payload["reason"], failed["reason"])
        self.assertFalse(receipt["orchestration"]["authorityGranted"])
        self.assertEqual(receipt["orchestration"]["campaigns"], full["orchestration"]["campaigns"])
        self.assertNotIn("assignment", failed)
        self.assertLess(len(json.dumps(graph)), len(json.dumps(full)) / 2)

    def test_packaged_continuation_uses_one_preview_and_replays_without_another_write(self):
        self.active(measured=False)
        self.checkpoint()
        self.review()
        self.go("expand-for-package", {})
        helper = fixture.ROOT / "skills/agile-iteration-method/scripts/aim_stories.py"

        def invoke(payload, *args):
            # Ignore checkout imports and run from the project, as an installed helper would.
            command = [sys.executable, "-E", str(helper), "--repo", str(self.repo), *args]
            result = subprocess.run(command, cwd=self.repo, input=json.dumps(payload),
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        preview = invoke({}, "continuation-context", "--compact")
        self.assertEqual(preview["nextAction"]["operation"], "activity")
        self.assertEqual(preview["context"]["assignment"]["activityId"], "implement")
        request = dict(operationId="finish-writer", contextSha256=preview["contextSha256"],
                       input=dict(sourcePaths=["app.py"], evidence=[self.evidence]))
        args = ("continue", "--receipt", "--expected-sha256", preview["storeSha256"])
        receipt = invoke(request, *args)
        self.assertEqual(receipt["executionGraph"]["recommendedIds"], ["integrate-review"])
        self.assertNotIn("assignment", receipt["executionGraph"]["activities"][0])
        before = (self.repo / s.FILE).read_bytes()
        replay = invoke(request, *args)
        self.assertTrue(replay["idempotent"])
        self.assertEqual(replay["continuation"], receipt["continuation"])
        self.assertEqual(replay["document"], receipt["document"])
        self.assertEqual((self.repo / s.FILE).read_bytes(), before)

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
        from aim_quality.behavior import probe
        def observed(value):
            return probe(self.repo, dict(sourcePaths=['app.py'], cases=[
                dict(id='F-OMITTED',method='Recover the order', expected='restored',observed=value)]))['evidence']
        self.active();self.checkpoint();self.review(negative=True)
        red=observed('missing')
        (self.repo/'app.py').write_text('Corrected recovery behavior.\n')
        self.reject('core-checkpoint',dict(deliveryId='DI-1',activityId='implement',attempt=1,
                    sourcePaths=['app.py'], evidence=[self.evidence],response='Fixed'),'regression')
        self.go('correct',dict(sourcePaths=['app.py'],evidence=[red,observed('restored')],
                response='Restored the original missing recovery behavior.'));self.review()
        before=copy.deepcopy(self.document['deliveries'][0]['activityReceipts'])
        resources=copy.deepcopy(self.document['orchestration'])
        self.go('expand',{})
        self.assertEqual(before,self.document['deliveries'][0]['activityReceipts'])
        self.assertEqual(resources,self.document['orchestration'])
        (self.repo/'app.py').write_text('Legitimate expanded product with retained corrected recovery.\n')
        self.go('complete',dict(sourcePaths=['app.py'],evidence=[self.evidence,observed('restored')]))
        s.load(self.repo)
        self.assertEqual(len(self.document['deliveries'][0]['activityReceipts']),1)
        self.assertEqual(len(self.document['deliveries'][0]['coreReviews']),2)
        self.assertEqual(self.document['deliveries'][0]['activityReceipts'][0]['attempt'],1)

    def test_final_review_regression_survives_rework_until_integrated_replay(self):
        from aim_quality.behavior import probe

        def observe(actual):
            return probe(self.repo, dict(sourcePaths=['app.py'], cases=[dict(
                id='F-save', method='Reopen order', expected=27, observed=actual)]))['evidence']

        def finish(attempt, findings):
            self.checkpoint()
            self.review()
            self.go('expand-'+str(attempt), {})
            proof = [self.evidence]
            if attempt == 2:
                self.reject('activity', dict(deliveryId='DI-1',activityId='implement',attempt=2,
                    session='actual-author',status='completed',sourcePaths=['app.py'],evidence=proof), 'F-save')
                self.assertEqual(self.document['deliveries'][0]['activityReceipts'][-1]['status'], 'running')
                proof = [self.evidence, red, observe(27)]
            self.go('finish-'+str(attempt), dict(sourcePaths=['app.py'], evidence=proof))
            self.go('review-start-'+str(attempt), dict(session='peer', actionKey='final-'+str(attempt)))
            advice = dict(deliveryId='DI-1', activityId='integrate-review', attempt=attempt,
                          sourcePaths=['app.py'])
            report = s.review_record(self.repo, dict(advice, finalized=True, findings=findings,
                reviewMode='independent', implementer=dict(id='writer',session='actual-author'),
                reviewer=dict(id='reviewer',session='peer'), outcomeAssessment=dict(
                    status='gap' if findings else 'met',summary='Reopened order after restart.')),
                self.token, handoff=True)
            result = s.execute(self.repo, 'activity', dict(advice, session='peer', status='completed',
                               evidence=[s.save_review_record(self.repo,report)]), self.token)
            self.document, self.token = result['document'], result['storeSha256']

        self.active()
        finish(1, [dict(id='F-save', severity='material', status='open', description='Wrong order.')])
        red = observe(17)
        (self.repo/'app.py').write_text('Recovered the right order.')
        self.mutate('rework', dict(deliveryId='DI-1', reason='Recover the correct order.'))
        self.go('fix-order', dict(session='actual-author',actionKey='restore-order'))
        finish(2, [])
        self.mutate('review', dict(deliveryId='DI-1',sourcePaths=['app.py']))
        record = s.review_record(self.repo, dict(deliveryId='DI-1', reviewMode='independent',
            implementer=dict(id='writer',session='actual-author'), reviewer=dict(id='reviewer',session='peer'),
            findings=[], outcomeAssessment=dict(status='met',summary='Order 27 recovered.')), self.token)
        report = s.save_review_record(self.repo, record)
        # The exact writer proof is reused and checked again at integrated validation.
        self.reject('validate', dict(deliveryId='DI-1',evidence=[report, observe(17)]), 'F-save')
        result = s.execute(self.repo, 'validate', dict(deliveryId='DI-1',evidence=[report]), self.token)
        self.assertEqual(result['document']['deliveries'][0]['status'], 'validation')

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

    def test_changed_source_during_review_recovers_same_delivery_through_continuation(self):
        self.active(measured=False)
        self.checkpoint()
        self.review()
        self.go('expand-first', {})
        self.go('finish-first', dict(sourcePaths=['app.py'], evidence=[self.evidence]))
        self.go('start-review', dict(session='independent-reviewer', actionKey='review-first'))
        delivery = self.document['deliveries'][0]
        original_scope = delivery['scopeSha256']
        original_approval = copy.deepcopy(delivery['approval'])
        original_write = copy.deepcopy(delivery['activityReceipts'][0])
        (self.repo / 'app.py').write_text('def recover(): return "recovered"\n')
        self.reject('activity', dict(deliveryId='DI-1', activityId='integrate-review',
            session='independent-reviewer', attempt=1, status='completed',
            sourcePaths=['app.py'], evidence=[self.evidence]), 'inputs changed since start.*continuation-context')

        process = subprocess.run([sys.executable, str(fixture.ROOT / 'scripts/aim_stories.py'),
            '--repo', str(self.repo), 'continuation-context'], input='{}', text=True, capture_output=True)
        self.assertEqual(process.returncode, 0, process.stderr)
        selected = json.loads(process.stdout)['nextAction']
        self.assertEqual(selected['requestTemplate'], dict(deliveryId='DI-1', activityId='integrate-review',
            status='failed', session='independent-reviewer', attempt=1))
        self.go('record-ended-review', dict(reason='Reviewer returned after its prerequisite changed.'))
        self.assertEqual(self.next()['nextAction']['requestTemplate']['activityId'], 'implement')
        self.go('start-correction', dict(session='actual-author', actionKey='check-corrected-source'))
        self.checkpoint()
        self.review()
        self.go('expand-current', {})
        self.go('finish-current', dict(sourcePaths=['app.py'], evidence=[self.evidence]))
        self.go('start-current-review', dict(session='independent-reviewer', actionKey='review-current'))
        self.mutate('activity', dict(deliveryId='DI-1', activityId='integrate-review', session='independent-reviewer',
            attempt=2, status='completed', sourcePaths=['app.py'], evidence=[self.evidence]))
        self.assertEqual(self.next()['nextAction']['operation'], 'measure')
        delivery = self.document['deliveries'][0]
        receipts = delivery['activityReceipts']
        self.assertEqual([r['status'] for r in receipts], ['completed','failed','completed','completed'])
        self.assertEqual(receipts[0], original_write)
        self.assertEqual(receipts[-1]['dependencies'][0]['receiptSha256'], s.digest(receipts[2]))
        self.assertEqual((delivery['scopeSha256'], delivery['approval']), (original_scope, original_approval))
        self.assertNotIn('acceptance', delivery)

        (self.repo / 'app.py').write_text('def recover(): return "more work"\n')
        exhausted = self.next()['nextAction']
        self.assertIsNone(exhausted['operation'])
        self.assertIn('request_owner_choice', exhausted['reason'])

    def test_failed_activity_with_current_prerequisites_can_continue(self):
        self.active(measured=False)
        self.mutate('activity', dict(deliveryId='DI-1', activityId='implement', status='failed',
            session='actual-author', attempt=1, reason='The host ended the first attempt.'))
        self.assertEqual(self.next()['nextAction']['requestTemplate'], dict(deliveryId='DI-1',
            activityId='implement', status='running', coordinatorSession='coordinator'))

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
