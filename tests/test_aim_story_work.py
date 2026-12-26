"""One checkout, separate hosts, no worker rounds for board administration."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import test_aim_stories as fixtures
from aim_stories import project_story_board, load, FILE


class StoryWork(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.StoryDeliveryTests()
        self.f.setUp()
        self.addCleanup(self.f.tmp.cleanup)
        self.repo = self.f.repo
        self.ids = ['US-BUYER', 'US-AGENT']
        self.proof = dict(author='copilot', reviewer='codex', sourcePaths=['app.py'],
                          summary='Recovered the order and verified the support timeline.',
                          criteria={sid+'/AC-1':'Restored order 42 is visible.' for sid in self.ids})

    def cli(self, action, body=None, token=None, fails=False):
        cmd = [sys.executable, str(Path(fixtures.__file__).parents[1]/'scripts/aim_stories.py'),
               '--repo', str(self.repo), action]
        if body:
            cmd += ['--expected-sha256', token or load(self.repo, check_evidence=False)[1]]
        response = subprocess.run(cmd, input=json.dumps(body), text=True, capture_output=True)
        if fails:
            self.assertNotEqual(response.returncode, 0)
            return response.stderr
        self.assertEqual(response.returncode, 0, response.stderr)
        return json.loads(response.stdout)

    def test_copilot_codex_claude(self):
        self.cli('move', dict(storyIds=self.ids, column='in_progress', note='Copilot: order 42'))
        current = self.cli('board')
        self.assertEqual(current['stories'][0]['work']['note'], 'Copilot: order 42')
        self.cli('move', dict(storyIds=self.ids, column='review', proof=self.proof))
        self.assertEqual(len(self.cli('approvals')['deliveries']), 2)
        answer = dict(storyIds=self.ids, decision='I accept both recovery and the timeline.')
        self.cli('finish', answer, current['storeSha256'], fails=True)
        self.cli('finish', answer)
        self.assertEqual([s['status'] for s in load(self.repo)[0]['stories']], ['done','done','draft'])
        self.assertEqual(self.cli('approvals')['deliveries'], [])

    def test_move_is_not_disposition_and_finish_is_independent(self):
        self.f.approve()
        original = self.f.document['deliveries'][0]
        self.cli('move', dict(storyIds=self.ids, column='backlog'))
        self.assertEqual(load(self.repo)[0]['deliveries'][0], original)
        self.cli('move', dict(storyIds=['US-BUYER'], column='in_progress'))
        board = project_story_board(self.repo)
        self.assertTrue(board['valid'], board['issues'])
        self.assertEqual([s['column'] for s in board['stories']], ['in_progress','backlog','backlog'])
        proof = dict(self.proof, criteria={'US-BUYER/AC-1': 'Order recovered.'})
        self.cli('finish', dict(storyIds=['US-BUYER'], proof=proof, decision='The buyer flow is accepted.'))
        self.assertEqual([s['status'] for s in load(self.repo)[0]['stories']], ['done','ready','draft'])
        self.cli('block', dict(deliveryId='DI-1', reason='Support unavailable'))
        self.assertEqual(load(self.repo)[0]['stories'][0]['status'], 'done')

    def test_reuse_ready_evidence_no_git_or_attempt(self):
        self.f.ready_for_acceptance()
        self.cli('finish', dict(storyIds=['US-AGENT'], decision='I accept the timeline.'))
        self.assertEqual(self.cli('approvals')['deliveries'][0]['deliveryQuestion']['storyIds'], ['US-BUYER'])
        self.cli('finish', dict(storyIds=['US-BUYER'], decision='I accept recovery.'))
        self.assertEqual(self.cli('approvals')['deliveries'], [])
        self.assertEqual(load(self.repo)[0]['deliveries'][0]['status'], 'completed')

    def test_preapproved_result_and_changed_files(self):
        self.cli('move', dict(storyIds=self.ids, column='review', sourcePaths=['app.py'],
                              decision='Both are accepted if verification succeeds.'))
        self.cli('finish', dict(storyIds=self.ids), fails=True)
        (self.repo/'other.py').write_text('unrelated')
        self.cli('finish', dict(storyIds=self.ids, proof=self.proof))
        self.assertEqual(self.cli('approvals')['deliveries'], [])

    def test_reviewed_snapshot_survives_checkout_drift(self):
        self.cli('move', dict(storyIds=self.ids, column='review', proof=self.proof))
        (self.repo/'app.py').write_text('new and unreviewed')
        answer = dict(storyIds=self.ids, decision='I accept the earlier reviewed result only.')
        self.cli('finish', answer, fails=True)
        self.assertEqual(self.cli('approvals')['deliveries'], [])
        self.assertIn('changed', self.cli('board')['stories'][0]['attention'])
        self.cli('finish', dict(answer, reviewedResult=True))
        self.assertEqual(load(self.repo)[0]['stories'][0]['work']['sources'], [self.f.binding])

    def test_technical_mandate_and_reserved_assessment(self):
        mandate = dict(shipAuto=True, storyIds=self.ids, instruction='I delegate these technical checks.')
        self.cli('move', dict(storyIds=self.ids, column='in_progress', technicalMandate='auto'), fails=True)
        item = dict(self.f.request['stories'][1], prerequisites=[dict(
            id='decision', text='Art direction', kind='owner_assessment', resolved=False)])
        self.f.mutate('refine', dict(stories=[item]))
        start = dict(storyIds=self.ids, column='in_progress', technicalMandate=mandate)
        self.cli('move', start, fails=True)
        self.f.mutate('refine', dict(stories=[dict(item, prerequisites=[])]))
        self.cli('move', start)
        self.cli('finish', dict(storyIds=self.ids, proof=self.proof))
        self.assertNotIn('decision', load(self.repo)[0]['stories'][0]['work'])

    def test_partial_cancel_preserves_decision(self):
        from test_aim_delivery_disposition import OwnerDispositionTests
        from aim_stories import closure_preview
        self.f.ready_for_acceptance()
        self.f.mutate('finish', dict(storyIds=['US-AGENT'], decision='Support is accepted.'))
        self.f.mutate('cancel', OwnerDispositionTests.decision(self.f,
                      OwnerDispositionTests.disposition_request(self.f)))
        self.assertEqual([s['status'] for s in load(self.repo)[0]['stories']], ['draft','done','draft'])
        closure_preview(self.repo, dict(epicId='EPIC-SUPPORT',
                        criteria=[dict(criterionId='AC-1', evidence=[self.f.evidence])]))

    def test_partial_does_not_accept_parked_sibling(self):
        self.f.ready_for_acceptance()
        self.f.mutate('move', dict(storyIds=['US-AGENT'], column='backlog'))
        item = self.cli('approvals')['deliveries'][0]
        self.assertEqual(item['operation'], 'finish')
        self.assertEqual(item['deliveryQuestion']['storyIds'], ['US-BUYER'])
        self.cli('accept', dict(deliveryId='DI-1', authority=self.f.authority(
            self.f.document['deliveries'][0]['acceptanceSha256'], self.f.acceptance)), fails=True)
        self.cli('finish', dict(storyIds=['US-BUYER'], decision='Buyer approved.'))
        self.assertEqual(self.cli('approvals')['deliveries'], [])
        self.assertTrue(self.cli('board')['stories'][1]['parked'])

    def test_active_writer_protected_parked_graph_cannot_dispatch(self):
        from test_aim_graph import GraphTests
        GraphTests.plan_graph(self.f)
        move = dict(storyIds=['US-BUYER'], column='backlog')
        start = dict(deliveryId='DI-1', activityId='A', status='running', session='copilot')
        self.cli('move', move)
        self.cli('activity', start, fails=True)
        self.cli('move', dict(move, column='in_progress'))
        self.cli('activity', start)
        self.cli('move', move, fails=True)
        self.cli('finish', dict(storyIds=['US-BUYER'], decision='Yes', proof=self.proof), fails=True)
        self.assertEqual(load(self.repo)[0]['deliveries'][0]['activityReceipts'][0]['status'], 'running')

    def test_no_git_deferred_acceptance(self):
        from test_aim_deferral import DeferralTests
        self.f.ready_for_acceptance()
        self.f.request_ref = lambda: DeferralTests.request_ref(self.f)
        self.f.mutate('execution-focus', DeferralTests.focus(self.f))
        (self.repo/'app.py').write_text('later edits')
        self.cli('finish', dict(storyIds=self.ids, reviewedResult=True, decision='Accept the reviewed pair.'))
        self.assertEqual(self.cli('approvals')['deliveries'], [])
        self.assertEqual(len(load(self.repo)[0]['deliveryDeferrals']), 1)

    def test_no_replay_or_skipped_review(self):
        before = (self.repo / FILE).read_bytes()
        for proof in [dict(self.proof, reviewer='copilot'), dict(self.proof, criteria={}),
                      dict(self.proof, sourcePaths=['../app.py'])]:
            self.cli('finish', dict(storyIds=self.ids, proof=proof, decision='Yes'), fails=True)
        self.cli('finish', dict(storyIds=self.ids, proof=self.proof), fails=True)
        self.cli('move', dict(storyIds=self.ids, column='done'), fails=True)
        self.assertEqual((self.repo / FILE).read_bytes(), before)

    def test_resumed_native_card_still_reaches_owner(self):
        self.f.approve()
        self.f.mutate('move', dict(storyIds=self.ids, column='backlog'))
        self.f.mutate('move', dict(storyIds=self.ids, column='in_progress', note='Same plan'))
        self.f.mutate('review', dict(deliveryId='DI-1', bindings=[self.f.binding]))
        self.f.mutate('validate', dict(deliveryId='DI-1', evidence=[self.f.evidence]))
        result = self.f.mutate('acceptance', dict(deliveryId='DI-1', evidence=[self.f.evidence],
                               criteria=self.f.criterion_evidence()))
        self.assertEqual(result['deliveryQuestion']['storyIds'], self.ids)
        self.assertEqual(self.cli('approvals')['deliveries'][0]['operation'], 'finish')
        self.assertTrue(all(s['waitingForOwner'] for s in self.cli('board')['stories'][:2]))
        self.cli('finish', dict(storyIds=self.ids, decision='I accept both.'))
        self.assertEqual(load(self.repo)[0]['stories'][0]['work']['note'], 'Same plan')

    def test_project_checks_apply_to_individual_decisions(self):
        from test_aim_project_checks import declare, RULE, CHECK
        declare(self.f, RULE)
        self.f.delivery_checks = [CHECK]
        self.f.approve()
        error = self.cli('finish', dict(storyIds=self.ids, proof=self.proof, decision='Accepted.'), fails=True)
        self.assertIn('QC-PLAYBACK', error)

    def test_early_decision_never_attaches_to_different_review_sources(self):
        self.f.ready_for_acceptance()
        (self.repo/'other.py').write_text('a different result')
        self.cli('move', dict(storyIds=self.ids, column='review', sourcePaths=['other.py'], decision='Accept this one.'))
        error = self.cli('finish', dict(storyIds=self.ids), fails=True)
        self.assertIn('previously approved result changed', error)

    def test_park_and_read_without_reconstructing_old_files(self):
        self.f.approve()
        (self.repo/self.f.plan_evidence['path']).unlink()
        before = self.f.document['deliveries'][0]
        current = self.cli('board')
        self.assertEqual(current['view'], 'placement')
        result = self.cli('move', dict(storyIds=self.ids, column='backlog'), current['storeSha256'])
        self.assertEqual(len(result['stories']), 2)
        self.assertTrue(all(s['parked'] for s in self.cli('board')['stories'][:2]))
        self.assertEqual(load(self.repo, check_evidence=False)[0]['deliveries'][0], before)
        with self.assertRaises(ValueError):
            load(self.repo)

    def selection(self, *ids):
        import aim_stories as stories
        return stories.board_summary(self.repo, ids)['move']

    def test_pause_bypasses_delivery_audits_and_full_receipt(self):
        from unittest.mock import patch
        import aim_stories as stories
        self.f.approve()
        plan = self.f.document['deliveries'][0]
        with patch.object(stories, 'validate_document', side_effect=AssertionError('full audit')), \
             patch.object(stories, '_verification_cache', side_effect=AssertionError('history')), \
             patch.object(stories, 'status_result', side_effect=AssertionError('delivery receipt')):
            board = stories.board_summary(self.repo)
            result = stories.execute(self.repo, 'move', dict(storyIds=self.ids,column='backlog'),
                                     board['storeSha256'])
        self.assertEqual(result['document']['deliveries'][0], plan)
        self.assertEqual(load(self.repo)[0], result['document'])

    def test_unrelated_card_can_change_between_read_and_move(self):
        import aim_stories as stories
        self.f.approve()
        a,b = self.ids
        first = self.selection(a)
        second = self.selection(b)
        both = self.selection(a,b)
        stories.execute(self.repo, 'move', dict(first,column='backlog',note='Keep this'))
        before = (self.repo/FILE).read_bytes()
        with self.assertRaisesRegex(ValueError,a):
            stories.execute(self.repo, 'move', dict(both,column='review'))
        self.assertEqual(before,(self.repo/FILE).read_bytes())
        stories.execute(self.repo, 'move', dict(second,column='review'))
        board = load(self.repo)[0]
        self.assertEqual(board['stories'][0]['work']['note'],'Keep this')
        self.assertEqual(board['stories'][1]['status'],'review')
        self.assertEqual(board['deliveries'],self.f.document['deliveries'])

    def test_scoped_move_cannot_change_authority_or_ignore_reservations(self):
        import aim_stories as stories
        from test_aim_graph import GraphTests
        GraphTests.plan_graph(self.f)
        a,b = self.ids
        old = self.selection(a)
        self.f.mutate('activity',dict(deliveryId='DI-1',activityId='A',status='running',session='writer'))
        before = (self.repo/FILE).read_bytes()
        for command,body in [('move',dict(old,column='backlog')),
                ('move',dict(old,column='done')),('finish',dict(old,decision='ok')),
                ('move',dict(old,column='review',proof=self.proof)),
                ('move',dict(old,column='review',decision='approved')),
                ('move',dict(old,column='backlog',storyIds=[b])),
                ('move',dict(storyIds=[b],column='backlog'))]:
            with self.assertRaises(ValueError):
                stories.execute(self.repo,command,body)
        self.assertEqual(before,(self.repo/FILE).read_bytes())

    def test_selected_card_integrity_and_duplicate_ids_fail_closed(self):
        import aim_stories as stories
        import hashlib,copy
        self.f.approve()
        self.f.mutate('move', dict(storyIds=self.ids,column='in_progress',note='unchanged'))
        for problem in ('work','duplicate','scope','version','status','reservation'):
            doc = copy.deepcopy(self.f.document)
            story = doc['stories'][0]
            if problem=='work': story['work']['note']='tampered'
            if problem=='duplicate': doc['stories'].append(story)
            if problem=='scope': story['title']='different'
            if problem=='version': doc['productBacklogVersion']='future'
            if problem=='status': story['status']='done'
            if problem=='reservation': doc['deliveries'][0]['activityReceipts']=[dict(activityId='wrong',status='running')]
            raw = json.dumps(doc).encode()
            (self.repo/FILE).write_bytes(raw)
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                stories.execute(self.repo,'move',dict(storyIds=self.ids,column='backlog'),hashlib.sha256(raw).hexdigest())
            self.assertEqual(raw,(self.repo/FILE).read_bytes())

    def test_two_clients_move_different_cards_but_same_card_has_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        self.f.approve()
        cmd = [sys.executable, str(Path(fixtures.__file__).parents[1]/'scripts/aim_stories.py'),
               '--repo',str(self.repo)]

        def read(sid):
            response = subprocess.check_output(cmd+['board','--story-id',sid],text=True)
            board = json.loads(response)
            self.assertEqual([s['id'] for s in board['stories']],[sid])
            return board['move']

        def write(data):
            return subprocess.run(cmd+['move'],input=json.dumps(data),capture_output=True,text=True)

        a,b = self.ids
        with ThreadPoolExecutor(max_workers=2) as pool:
            requests = [dict(read(sid),column='in_progress',note=sid) for sid in self.ids]
            results = list(pool.map(write,requests))
            self.assertEqual([r.returncode for r in results],[0,0],results)
            self.assertEqual([s['work']['note'] for s in load(self.repo)[0]['stories'][:2]],self.ids)
            current = read(a)
            results = list(pool.map(write,[dict(current,column=c) for c in ('review','backlog')]))
            self.assertEqual(sorted(r.returncode for r in results),[0,1])
            loser = next(r for r in results if r.returncode)
            self.assertFalse(json.loads(loser.stderr)['committed'])
            self.assertIn(a,loser.stderr)
            self.assertEqual(load(self.repo)[0]['stories'][1]['work']['note'],b)

    def test_unrelated_history_stays_opaque_until_delivery(self):
        import aim_stories as stories
        self.f.approve()
        self.f.document['deliveries'][0]['qualityPlan']['checks'][0]['kind']='invalid'
        path = self.repo/FILE
        path.write_text(json.dumps(self.f.document))
        selection = self.selection(self.ids[0])
        result = stories.execute(self.repo,'move',dict(selection,column='backlog'))
        self.assertEqual(result['document']['deliveries'],self.f.document['deliveries'])
        unchanged = path.read_bytes()
        with self.assertRaises(ValueError):
            stories.execute(self.repo,'finish',dict(storyIds=self.ids,decision='Approved',proof=self.proof),
                            result['storeSha256'])
        self.assertEqual(path.read_bytes(),unchanged)

    def test_placement_token_covers_changed_dependency_and_never_replaces_whole_store_guard(self):
        import aim_stories as stories
        a,b = self.ids
        self.f.mutate('finish',dict(storyIds=[b],decision='Approved',proof=dict(self.proof,
            criteria={b+'/AC-1':'Observed'})))
        doc = self.f.document
        doc['stories'][0]['dependsOn']=[b]
        path = self.repo/FILE
        path.write_text(json.dumps(doc))
        selection = self.selection(a)
        doc['stories'][1]['revision']+=1
        path.write_text(json.dumps(doc))
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError,a):
            stories.execute(self.repo,'move',dict(selection,column='in_progress'))
        self.assertEqual(before,path.read_bytes())
