"""A later verified outcome is a distinct owner decision, never a historical Git match."""
import copy
import hashlib
import json
import unittest

import test_aim_revision as revision
from aim_quality.deferral import digest
from aim_quality.source_request import publish, read_record


class RecheckTests(unittest.TestCase):
    git = revision.RevisionTests.git
    prepare = revision.RevisionTests.prepare
    cli = revision.RevisionTests.cli

    def setup_case(self, pinned=False):
        c = self.prepare(pinned)
        d = c.document['deliveries'][0]
        self.report = dict(version=1, deliveryId=d['id'], acceptanceSha256=d['acceptanceSha256'],
            commit=self.b, sources=[dict(path='app.py', sha256=hashlib.sha256(b'later product\n').hexdigest())],
            criteria=[dict(storyId=r['storyId'], criterionId=r['criterionId'], result='met',
                           observation='Replayed against later build', evidence=[c.artifact('later.log', 'Both flows pass')])
                      for r in d['criterionEvidence']], limitations=['Original executable not retested.'])
        self.answer = publish(c.repo, dict(version=1, request=dict(kind='user', threadId='fixture',
            messageId='M3', text='Accept DI-1 on the recheck of ' + self.b), references=[],
            decisiveOutcomes=[dict(id='ACCEPT',text='Accept the rechecked requirements.')], nonGoals=[]))
        return c

    def inputs(self, report=None, **review_changes):
        ref = self.case.artifact('recheck.json', json.dumps(report or self.report))
        assessment = dict(version=1, sources=[ref], reviewMode='independent',
                          implementers=[dict(id='tester', session='test-session')],
                          reviewer=dict(id='reviewer', session='review-session'), findings=[],
                          outcomeAssessment=dict(status='met', summary='Both outcomes verified on the later version.'))
        assessment.update(review_changes)
        review = self.case.artifact('review-later.json', json.dumps(assessment))
        return dict(deliveryId='DI-1', recheck=ref, review=review, originalRequest=self.answer)

    def context(self, report=None, reject=False, **review_changes):
        data = self.inputs(report, **review_changes)
        result = self.cli('recheck-context', data=data, reject=reject)
        if reject:
            return
        self.assertEqual(result['storeSha256'], self.case.token)
        self.assertEqual(result['scope']['commit'], (report or self.report)['commit'])
        return dict(deliveryId='DI-1', recheck=data['recheck'], review=data['review'],
                    authority=self.case.authority(result['scopeSha256'], self.answer))

    def reject_on_both_paths(self, report, expected):
        """Exercise preview and the write directly with a correctly bound legacy scope."""
        c = self.case
        data = self.inputs(report)
        event = c.document['deliveryDeferrals'][-1]
        scope = dict(operation='accept-recheck', deliveryId='DI-1',
                     acceptanceSha256=report['acceptanceSha256'], deferralSha256=digest(event),
                     originalCommit=(event['candidate'] or {}).get('commit'), commit=report['commit'],
                     recheck=data['recheck'], review=data['review'], originalRequest=self.answer)
        request = dict(deliveryId='DI-1', recheck=data['recheck'], review=data['review'],
                       authority=c.authority(digest(scope), self.answer))
        for args, payload in [(('recheck-context',), data),
                              (('accept-recheck', '--expected-sha256', c.token), request)]:
            error = self.cli(*args, data=payload, reject=True)
            self.assertIn(expected, error['error'])
        self.assertFalse(list((c.repo / '.aim').glob('accepted-recheck-*')))

    def test_plan_and_deferral_cannot_be_the_only_new_observation(self):
        c = self.setup_case(True)
        event = c.document['deliveryDeferrals'][0]
        refs = [c.approval, c.plan_evidence, event['context']['originalRequest'],
                {k: event['authority'][k] for k in ('path', 'sha256')},
                c.artifact('renamed.log', (c.repo / c.approval['path']).read_text())]
        for ref in refs:
            with self.subTest(path=ref['path']):
                report = copy.deepcopy(self.report)
                report['criteria'][0]['evidence'] = [ref]
                self.reject_on_both_paths(report, 'new evidence')
        # A shared fresh run can cover both criteria, with older context alongside.
        self.report['criteria'][0]['evidence'].append(c.plan_evidence)
        self.cli('accept-recheck', '--expected-sha256', c.token, data=self.context())

    def test_defer_message_cannot_double_as_acceptance_even_if_repackaged(self):
        c = self.setup_case(True)
        fresh = self.answer
        self.answer = c.document['deliveryDeferrals'][0]['context']['originalRequest']
        self.reject_on_both_paths(self.report, 'owner message')
        old = read_record(c.repo, self.answer)
        old['decisiveOutcomes'][0]['text'] = 'Another interpretation of the same message.'
        self.answer = publish(c.repo, old)
        self.reject_on_both_paths(self.report, 'owner message')
        self.answer = fresh
        self.cli('accept-recheck', '--expected-sha256', c.token, data=self.context())

    def test_unpinned_original_with_correct_hash_needs_historical_acceptance(self):
        c = self.setup_case()
        original = c.document['deliveries'][0]['productBindings']
        self.reject_on_both_paths(dict(self.report, commit=self.a, sources=original), 'accept-revision')
        # The matching original is still eligible on its existing path.
        req = revision.RevisionTests.request(self)
        self.cli('accept-revision', '--expected-sha256', c.token, data=req)

    def test_unpinned_unrelated_history_is_not_a_later_build(self):
        self.setup_case()
        self.git('checkout', '-q', '--orphan', 'other')
        self.git('commit', '-qm', 'Different project history')
        self.reject_on_both_paths(dict(self.report, commit=self.git('rev-parse','HEAD')), 'ancestor')

    def test_unpinned_recheck_finds_older_review_without_touching_local_work(self):
        c = self.setup_case()
        app = c.repo / 'app.py'
        app.write_text('third version\n')
        self.git('commit', '-qam', 'Third version')
        self.report.update(commit=self.git('rev-parse', 'HEAD'),
                           sources=[dict(path='app.py', sha256=hashlib.sha256(app.read_bytes()).hexdigest())])
        self.answer = publish(c.repo, dict(version=1, request=dict(kind='user', threadId='fixture',
            messageId='M4', text='Accept DI-1 on the recheck of ' + self.report['commit']), references=[],
            decisiveOutcomes=[dict(id='ACCEPT', text='Accept the rechecked requirements.')], nonGoals=[]))
        app.write_text('uncommitted work\n')
        req = self.context()
        self.cli('accept-recheck', '--expected-sha256', c.token, data=req)
        self.assertEqual(app.read_text(), 'uncommitted work\n')
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.report['commit'])

    def test_accept_changed_unpinned_release_preserves_history_and_sibling(self):
        c = self.setup_case()
        c.new_scope()
        before = copy.deepcopy(c.document)
        req = self.context()
        args = ('accept-recheck','--expected-sha256',c.token,'--receipt')
        result = self.cli(*args, data=req)
        self.assertEqual(result['acceptedRecheck']['commit'],self.b)
        self.assertIsNone(result['acceptedRecheck']['originalCommit'])
        doc, sha = revision.stories.load(c.repo)
        self.assertEqual(doc['revision'], before['revision']+1)
        self.assertEqual(doc['deliveries'][1],before['deliveries'][1])
        d = doc['deliveries'][0]
        self.assertEqual(d['status'],'accepted')
        for key in ('productBindings','reviewEvidence','validationEvidence','acceptanceSha256','criterionEvidence'):
            self.assertEqual(d[key],before['deliveries'][0][key])
        self.assertEqual([s['status'] for s in doc['stories'] if s['id'] in ('US-BUYER','US-AGENT')],['done','done'])
        self.assertEqual((c.repo/'app.py').read_text(),'uncommitted work\n')
        self.assertEqual(self.cli('approvals')['deliveries'],[])
        board = revision.stories.project_story_board(c.repo)
        self.assertTrue(board['valid'], board['issues'])
        self.assertNotIn('acceptedRevision',board['deliveries'][0])
        self.assertEqual(board['deliveries'][0]['acceptedRecheck'],result['acceptedRecheck'])
        self.cli('accept-recheck','--expected-sha256',sha,data=req,reject=True)
        (c.repo/'.aim/evidence/later.log').write_text('changed')
        with self.assertRaises(ValueError):
            revision.stories.load(c.repo)

    def test_require_complete_current_evidence_and_real_git_sources(self):
        c = self.setup_case()
        r = self.report
        for change in (dict(criteria=r['criteria'][:1]), dict(criteria=r['criteria'][:1]*2),
                       dict(criteria=[dict(row,result='open') for row in r['criteria']]),
                       dict(criteria=[dict(row,evidence=[c.evidence]) for row in r['criteria']]),
                       dict(deliveryId='DI-OTHER'), dict(acceptanceSha256='0'*64),
                       dict(commit=self.a),dict(commit=self.b[:8]),dict(sources=[]),
                       dict(sources=[dict(path='elsewhere',sha256='0'*64)])):
            with self.subTest(change=change):
                self.context(dict(r,**change),reject=True)

    def test_recheck_review_is_independent_and_bound_to_the_report(self):
        c = self.setup_case()
        self.context(reject=True, reviewer=dict(id='reviewer', session='test-session'))
        self.context(reject=True, sources=[c.evidence])
        self.context(reject=True, outcomeAssessment=dict(status='gap', summary='One flow is still broken.'))
        self.context(reject=True, findings=[dict(id='F1',severity='material',status='open',description='Blocker')])
        req = self.context()
        (c.repo / req['review']['path']).write_text('{}')
        self.cli('accept-recheck','--expected-sha256',c.token,data=req,reject=True)

    def test_changed_old_evidence_and_nonhuman_authority_are_rejected(self):
        c = self.setup_case()
        req = self.context()
        args = ('accept-recheck', '--expected-sha256', c.token)
        self.cli(*args, data=dict(req, authority=dict(req['authority'], kind='agent')), reject=True)
        old = c.document['deliveries'][0]['reviewEvidence'][0]
        (c.repo / old['path']).write_text('altered original review')
        self.cli(*args, data=req, reject=True)

    def test_pinned_recheck_requires_a_descendant_of_the_reviewed_release(self):
        self.setup_case(True)
        self.git('checkout', '-q', '--orphan', 'independent')
        self.git('commit', '-qm', 'Unrelated, identical later tree')
        self.context(dict(self.report, commit=self.git('rev-parse', 'HEAD')), reject=True)

    def test_owner_scope_cas_commit_and_proof_are_not_interchangeable(self):
        c = self.setup_case(True)
        req = self.context()
        args = ('accept-recheck','--expected-sha256',c.token)
        self.cli(*args, data=dict(req,authority=c.authority(self.report['acceptanceSha256'],self.answer)),reject=True)
        self.cli(*args, data=dict(req,authority=dict(req['authority'],**self.owner)),reject=True)
        self.cli('accept-recheck','--expected-sha256','0'*64,data=req,reject=True)
        self.git('commit','--allow-empty','-qm','Same tree')
        alternate = self.context(dict(self.report,commit=self.git('rev-parse','HEAD')))
        self.cli(*args,data=dict(alternate,authority=req['authority']),reject=True)
        req = self.context()
        proof = c.repo / '.aim/evidence/later.log'
        proof.write_text('changed proof')
        self.cli(*args,data=req,reject=True)
        proof.write_text('Both flows pass')
        self.cli(*args,data=req)
        record = revision.stories.project_story_board(c.repo)['deliveries'][0]
        self.assertEqual(record['acceptedRecheck']['originalCommit'],self.a)

    def test_board_keeps_verified_recheck_when_an_unrelated_checkout_is_stale(self):
        from unittest.mock import patch
        c = self.setup_case()
        self.cli('accept-recheck', '--expected-sha256', c.token, data=self.context())
        verify = revision.stories.verify_evidence

        def stale_sibling(repo, document, *, cache=None, live_id=None):
            if live_id is None:
                raise revision.stories.StoryError('Evidence changed: unrelated.py.')
            return verify(repo, document, cache=cache, live_id=live_id)

        with patch.object(revision.stories, 'verify_evidence', stale_sibling):
            board = revision.stories.project_story_board(c.repo)
            self.assertFalse(board['valid'])
            self.assertEqual(board['deliveries'][0]['acceptedRecheck']['commit'], self.b)
            self.assertEqual(board['approvals']['deliveries'], [])
