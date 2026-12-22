"""Read-only approvals from real Native deliveries and exception decisions."""
import json
import subprocess
import sys
import unittest

import test_aim_deferral as deferred
import test_aim_observation_decisions as observed
import test_aim_parallel_stories as parallel
import test_aim_story_links as links
import aim_observations
import aim_stories


class ApprovalTests(unittest.TestCase):
    cli = parallel.ParallelStories.cli

    def fixture(self, cls=deferred.DeferralTests):
        case = cls()
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.repo = case.repo
        case.cli = self.cli
        return case

    def read(self, *options, reject=None):
        files = [self.repo / aim_stories.FILE, self.repo / aim_observations.FILE]
        before = [p.read_bytes() if p.exists() else None for p in files]
        proc = subprocess.run([sys.executable, str(self.cli), '--repo', str(self.repo), 'approvals', *options],
                              capture_output=True, text=True, timeout=20)
        self.assertEqual(before, [p.read_bytes() if p.exists() else None for p in files])
        if reject:
            self.assertNotEqual(proc.returncode, 0)
            self.assertRegex(proc.stderr, reject)
            return
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_only_requested_human_plans_in_separate_section(self):
        case = self.fixture()
        self.assertEqual(self.read('--footer'), {'count': 0})
        case.plan()
        self.assertEqual(self.read()['plans'], [])
        case.mutate('cancel', dict(deliveryId='DI-1', reason='Withdraw unapproved proposal'))
        case.mutate('plan', dict(id='DI-2', title='Explain orders', goal='Help both sides',
            storyIds=['US-BUYER','US-AGENT'], planEvidence=[case.plan_evidence], planApprovalRequested=True))
        overview = self.read()
        self.assertEqual([item['deliveryId'] for item in overview['plans']], ['DI-2'])
        self.assertEqual(overview['deliveries'], [])
        self.assertEqual(self.read('--footer'), {'count':0})
        plan = self.read('--delivery-id','DI-2')['selected']
        self.assertEqual(plan['operation'], 'approve')
        case.mutate('approve', dict(deliveryId='DI-2', authority=case.authority(plan['scopeSha256'])))
        self.assertEqual(self.read()['plans'], [])
        self.read('--delivery-id','DI-2', reject='pending')

    def test_deferred_snapshot_stays_visible_and_requires_fresh_resume(self):
        case = self.fixture()
        case.ready_for_acceptance()
        case.mutate('execution-focus', case.focus())
        case.new_scope()
        before = case.document['deliveries'][1]
        item = self.read('--delivery-id','DI-1')['selected']
        self.assertEqual(item['operation'], 'execution-focus')
        self.assertTrue(item['deferred'])
        self.assertEqual(aim_stories.project_story_board(self.repo)['stories'][0]['reviewLabel'], 'Deferred · recheck')
        self.assertIn('deferred', self.read('--footer')['message'])
        self.assertNotIn('ready', self.read('--footer')['message'])
        case.reject(dict(deliveryId='DI-1', authority=case.authority(item['scopeSha256'])), 'deferred', 'accept')
        case.mutate('execution-focus', case.focus('resume'))
        now = self.read('--delivery-id','DI-1')['selected']
        self.assertEqual(now['operation'], 'accept')
        case.mutate('accept', dict(deliveryId='DI-1', authority=case.authority(now['scopeSha256'],case.acceptance)))
        self.assertEqual(case.document['deliveries'][1], before)
        self.assertEqual(self.read('--footer'), {'count':0})

    def test_human_finals_once_per_delivery_exclude_delegation_and_stale_results(self):
        case = self.fixture()
        case.ready_for_acceptance()
        board = aim_stories.project_story_board(self.repo)
        listing = self.read()
        self.assertEqual(board['approvals'], listing)
        self.assertEqual(len(listing['deliveries']), 1)
        self.assertEqual(len(listing['deliveries'][0]['stories']), 2)
        self.assertIn('1 delivery ready', self.read('--footer')['message'])
        self.assertEqual(self.read('--footer','--presented','DI-1','--presented','DI-1'), {'count':0})
        self.read('--delivery-id','DI-1','--review-sha256','0'*64, reject='changed')
        (self.repo/'app.py').write_text('Unreviewed change')
        self.assertNotIn('message', self.read('--footer'))
        self.read('--delivery-id','DI-1',reject='pending')
        other = self.fixture(parallel.ParallelStories)
        delegated = self.complete(other, 'FOREST', delegated=True)
        self.assertNotIn('deliveryQuestion', delegated)
        self.assertNotIn('deliveryReminder', delegated)
        self.assertNotIn('deliveryQuestion', other.call('continuation-context', dict(deliveryId='DI-FOREST')))
        stories = {s['id']:s for s in aim_stories.project_story_board(self.repo)['stories']}
        self.assertEqual(stories['US-FOREST']['reviewLabel'], 'Delegated review')
        self.assertNotIn('reviewLabel', stories['US-DUEL'])
        self.assertEqual(self.read()['deliveries'], [])
        self.assertEqual(self.read('--footer'), {'count':0})

    def complete(self, case, key, *, delegated=False, running=False):
        if not running:
            case.plan(key, delegated=delegated)
            case.call('activity', case.start(key))
        (case.repo/case.paths[key]).write_text(case.goals[key])
        case.call('core-checkpoint', dict(deliveryId='DI-'+key,activityId='implement', attempt=1,
            sourcePaths=[case.paths[key]], evidence=[case.evidence(key,'checkpoint')]))
        case.finish_writer(key)
        proof = case.review(key)
        validation = [case.evidence(key,'validation')]
        submission = dict(howToTest='Open '+case.paths[key]+' and check '+case.goals[key],
            evidence=validation, criteria=[dict(storyId='US-'+key, criterionId='AC-1', evidence=validation)])
        if key == 'DUEL':
            return case.advance(key,'validate', evidence=[proof], acceptance=submission)
        validated = case.advance(key,'validate',evidence=[proof])
        self.assertNotIn('deliveryQuestion', validated)
        return case.advance(key,'acceptance',**submission)

    def test_two_finals_target_only_one_and_leave_parallel_work_running(self):
        case = self.fixture(parallel.ParallelStories)
        case.plan('DUEL')
        case.call('activity', case.start('DUEL'))
        first = self.complete(case,'FOREST')
        self.assertEqual(first['deliveryQuestion']['deliveryId'],'DI-FOREST')
        self.assertNotIn('deliveryReminder', first)
        self.assertEqual([i['deliveryId'] for i in self.read()['deliveries']], ['DI-FOREST'])
        current = self.complete(case,'DUEL',running=True)
        question = current['deliveryQuestion']
        self.assertEqual(question['deliveryId'],'DI-DUEL')
        self.assertEqual(question['scopeSha256'], case.delivery('DUEL')['acceptanceSha256'])
        self.assertIn('shield.py',question['howToTest'])
        self.assertIn('Equip the shield',question['question'])
        self.assertIn('?',question['question'])
        self.assertIn('publish',question['meaning'])
        self.assertEqual(question['choices'],['Accept this result', 'Request changes', 'Review later'])
        resumed = case.call('continuation-context', dict(deliveryId='DI-DUEL'), '--compact')
        self.assertEqual(resumed['deliveryQuestion'], question)
        self.assertNotIn('deliveryReminder', resumed)
        self.assertEqual(current['deliveryReminder'],self.read('--footer','--presented','DI-DUEL'))
        self.assertEqual(current['deliveryReminder']['count'],1)
        self.assertEqual(case.delivery('DUEL')['status'],'acceptance')
        footer = self.read('--footer')
        self.assertEqual(footer['count'], 2)
        self.assertEqual(footer['message'].count('/aim approvals'), 1)
        self.assertIn('/aim ui', footer['message'])
        self.assertEqual(self.read('--footer','--presented','DI-DUEL')['count'],1)
        self.read('--delivery-id','DI-DUEL','--delivery-id','DI-FOREST', reject='one|single')
        self.read('--delivery-id','all',reject='pending')
        forest = case.delivery('FOREST')
        target = self.read('--delivery-id','DI-DUEL')['selected']
        self.assertEqual(target['scopeSha256'],case.delivery('DUEL')['acceptanceSha256'])
        self.assertEqual(target['stories'][0]['id'],'US-DUEL')
        self.assertIn('Equip the shield', target['stories'][0]['criteria'][0])
        result = case.advance('DUEL', 'accept', authority=case.decision('DUEL'))
        self.assertEqual(result['deliveryReminder'], self.read('--footer'))
        self.assertEqual(case.delivery('FOREST'),forest)
        self.read('--delivery-id','DI-DUEL',reject='pending')
        self.assertNotIn('deliveryReminder', case.advance('FOREST','accept',authority=case.decision('FOREST')))
        self.assertEqual(self.read('--footer'),{'count':0})

    def test_incomplete_failed_or_unverified_observation_cannot_ask_or_accept(self):
        for failure in ('failed', 'unverified', 'missing input'):
            with self.subTest(failure=failure):
                case = self.fixture(observed.AutomaticDecisionTests)
                case.entry['id'] = 'snapshot-2'
                if failure == 'failed':
                    case.entry['activities'][1].update(status='failed', reason='Owner test failed')
                elif failure == 'unverified':
                    case.entry['activities'] = [case.entry['activities'][1]]
                    case.entry['activities'][0]['dependsOn'] = []
                else:
                    for story in case.entry['stories']:
                        story['prerequisites'].append(dict(id='INPUT', text='Missing input', resolved=False, kind='input'))
                aim_observations.import_entry(self.repo, case.request, case.first['storeSha256'])
                self.assertEqual(self.read('--footer'), {'count': 0})
                self.assertFalse(case.board()['US-OBS']['ownerHandoff']['ready'])
                with self.assertRaisesRegex(ValueError, 'verify'):
                    aim_observations.record_decision(self.repo, *case.request_for())

    def test_failed_correction_blocks_only_affected_original_story(self):
        case = self.fixture(links.StoryLinkTests)
        case.correction['entry']['activities'][1].update(status='failed', reason='Owner test failed')
        case.ready_correction()
        case.resubmit_original()
        items = self.read()['deliveries']
        self.assertEqual([i['deliveryId'] for i in items], ['LOOP-EXCEPTION'])
        self.assertEqual(items[0]['deliveryQuestion']['storyIds'], ['US-OBS-SECOND'])
        with self.assertRaisesRegex(ValueError, 'verify'):
            aim_observations.record_decision(self.repo, *case.decision())

    def test_new_correction_prevents_question_on_stale_resume(self):
        case = self.fixture(links.StoryLinkTests)
        f = case.case.fixture
        f.request_ref = lambda: deferred.DeferralTests.request_ref(f)
        f.ready_for_acceptance()
        f.mutate('execution-focus', deferred.DeferralTests.focus(f))
        case.correction['ledgerSha256'] = aim_observations.fingerprint(self.repo, aim_observations.LEDGER)
        case.correction['entry']['stories'][0]['corrects'] = [case.link('DI-1', 'US-BUYER')]
        case.publish()
        before = (self.repo / aim_stories.FILE).read_bytes()
        with self.assertRaisesRegex(ValueError, 'Correction context changed'):
            f.mutate('execution-focus', deferred.DeferralTests.focus(f, 'resume'))
        self.assertEqual(before, (self.repo / aim_stories.FILE).read_bytes())
        self.assertNotIn('deliveryQuestion', self.read('--delivery-id', 'DI-1')['selected'])

    def test_observation_review_rechecks_the_actual_snapshot_and_excludes_rejected_stories(self):
        case = self.fixture(observed.AutomaticDecisionTests)
        request, token = case.request_for(decision='changes_requested')
        result = aim_observations.record_decision(self.repo, request, token)
        item = self.read('--delivery-id','LOOP-EXCEPTION')['selected']
        self.assertEqual([s['id'] for s in item['stories']],['US-OBS-SECOND'])
        case.entry['id'] = 'snapshot-2'
        case.entry['sources'] = [case.fixture.artifact('updated.md', 'Revised proof.')]
        aim_observations.import_entry(self.repo,case.request,result['storeSha256'])
        self.read('--delivery-id','LOOP-EXCEPTION','--review-sha256',item['reviewSha256'],reject='changed')

    def test_current_exception_submission_asks_only_after_checks(self):
        case = self.fixture(observed.AutomaticDecisionTests)
        token = case.first['storeSha256']
        path = self.repo / 'observation.json'
        case.entry['howToTest'] = 'Open the training room and jump without moving. Check the camera stays still.'
        for status in ('failed', 'completed'):
            case.entry.update(id='snapshot-' + status)
            case.entry['activities'][0].update(status=status)
            path.write_text(json.dumps(case.request))
            proc = subprocess.run([sys.executable, str(self.cli.with_name('aim_observations.py')), 'import',
                                   '--repo', str(self.repo), '--input', str(path), '--expected-sha256', token],
                                  capture_output=True, text=True, timeout=20)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            token = result['storeSha256']
            self.assertNotIn('deliveryReminder', result)
            if status == 'failed':
                self.assertNotIn('deliveryQuestion', result)
            else:
                question = result['deliveryQuestion']
                self.assertEqual(question['howToTest'], case.entry['howToTest'])
                self.assertEqual(question, self.read()['deliveries'][0]['deliveryQuestion'])

    def test_observation_decision_uses_only_remaining_stories(self):
        case = self.fixture(observed.AutomaticDecisionTests)
        request, token = case.request_for()
        aim_observations.record_decision(self.repo,request,token)
        item = self.read('--delivery-id','LOOP-EXCEPTION')['selected']
        self.assertEqual(item['operation'],'decision-context')
        self.assertEqual([s['id'] for s in item['stories']],['US-OBS-SECOND'])
        request, token = case.request_for(ids=['US-OBS-SECOND'],ident='second-choice')
        self.assertEqual(item['scopeSha256'],request['scopeSha256'])
        aim_observations.record_decision(self.repo,request,token)
        self.assertEqual(self.read('--footer'),{'count':0})
