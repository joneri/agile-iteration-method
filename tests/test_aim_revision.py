"""A later checkout must never receive the decision for an older release."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import test_aim_deferral as deferred
import aim_stories as stories
from aim_quality.source_request import publish

CLI = Path(__file__).resolve().parents[1] / 'skills/agile-iteration-method/scripts/aim_stories.py'


class RevisionTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), '-c', 'user.name=Fixture',
            '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgSign=false', *args], text=True).strip()

    def prepare(self, pinned=True, extra=None):
        c = deferred.DeferralTests()
        c.setUp()
        self.addCleanup(c.doCleanups)
        self.repo = c.repo
        self.git('init', '-q')
        if extra:
            (self.repo / 'design.md').write_text('design v1')
            self.git('add', 'design.md')
        self.git('add', 'app.py')
        self.git('commit', '-qm', 'Reviewed release')
        self.a = self.git('rev-parse', 'HEAD')
        if extra:
            from unittest.mock import patch
            import test_aim_stories as fixture
            review = fixture.review_evidence
            with patch.object(fixture, 'review_evidence', lambda case: review(case, sources=[c.binding, extra])):
                c.ready_for_acceptance()
        else:
            c.ready_for_acceptance()
        c.mutate('execution-focus', c.focus(**({'candidateCommit': self.a} if pinned else {})))
        (c.repo / 'app.py').write_text('later product\n')
        self.git('commit', '-qam', 'B')
        self.b = self.git('rev-parse', 'HEAD')
        (c.repo / 'app.py').write_text('uncommitted work\n')
        self.owner = publish(c.repo, dict(version=1, request=dict(kind='user', threadId='fixture',
            messageId='M2', text='Accept only revision ' + self.a), references=[],
            decisiveOutcomes=[dict(id='ACCEPT', text='Accept the reviewed release.')], nonGoals=[]))
        self.case = c
        return c

    def cli(self, *args, data=None, reject=False):
        before = (self.repo / stories.FILE).read_bytes()
        p = subprocess.run([sys.executable, '-B', str(CLI), '--repo', str(self.repo), *args],
                           input=json.dumps(data), text=True, capture_output=True, timeout=20)
        if reject or args[0] == 'approvals':
            self.assertEqual(before, (self.repo / stories.FILE).read_bytes())
        self.assertEqual(p.returncode, int(reject), p.stderr or p.stdout)
        return json.loads(p.stderr if reject else p.stdout)

    def request(self):
        selected = self.cli('approvals', '--delivery-id', 'DI-1', '--candidate-commit', self.a)
        self.assertEqual(selected['selected']['revision']['checkout'], 'changed')
        self.assertEqual(selected['storeSha256'], self.case.token)
        return dict(deliveryId='DI-1', candidateCommit=self.a,
                    authority=self.case.authority(selected['revisionScopeSha256'], self.owner))

    def test_accept_pinned_release_once_preserving_later_work(self):
        c = self.prepare()
        c.new_scope()
        old = c.document['deliveries'][0]
        item = self.cli('approvals')['deliveries'][0]
        self.assertEqual(item['revision']['commit'], self.a)
        request = self.request()
        args = ('accept-revision', '--expected-sha256', c.token, '--receipt')
        self.cli(*args, data=request)
        doc, sha = stories.load(c.repo)
        self.assertEqual(doc['revision'], c.document['revision']+1)
        self.assertEqual(doc['deliveries'][1], c.document['deliveries'][1])
        delivery = doc['deliveries'][0]
        self.assertEqual(delivery['status'], 'accepted')
        self.assertEqual(delivery['reviewEvidence'], old['reviewEvidence'])
        self.assertEqual(delivery['productBindings'], old['productBindings'])
        self.assertEqual(self.git('rev-parse','HEAD'), self.b)
        self.assertEqual((c.repo / 'app.py').read_text(), 'uncommitted work\n')
        self.assertEqual(self.cli('approvals')['deliveries'], [])
        self.assertEqual(stories.project_story_board(c.repo)['deliveries'][0]['acceptedRevision'], self.a)
        self.cli(*args, data=request, reject=True)
        self.cli('accept-revision','--expected-sha256',sha,data=request,reject=True)

    def test_unpinned_requires_exact_commit_and_distinct_decision(self):
        c = self.prepare(False)
        self.assertIsNone(self.cli('approvals')['deliveries'][0]['revision']['commit'])
        for bad in (self.b, self.a[:12], '0'*40):
            self.cli('approvals','--delivery-id','DI-1','--candidate-commit',bad,reject=True)
        req = self.request()
        self.git('commit','--allow-empty','-qm','Other revision')
        self.git('checkout','-q',self.a,'--','app.py')
        self.git('commit','-qm','Same source bytes, different commit')
        other = self.git('rev-parse','HEAD')
        self.cli('accept-revision','--expected-sha256',c.token,data=dict(req,candidateCommit=other),reject=True)
        (c.repo/'app.py').unlink()
        self.cli('accept-revision','--expected-sha256',c.token,data=req)
        self.assertEqual(stories.load(c.repo)[0]['deliveries'][0]['status'],'accepted')
        self.assertFalse((c.repo/'app.py').exists())

    def test_reject_replaced_git_objects_changed_review_and_wrong_pin(self):
        c = self.prepare()
        req = self.request()
        self.cli('approvals','--delivery-id','DI-1','--candidate-commit',self.b,reject=True)
        self.git('replace',self.b,self.a)
        self.cli('approvals','--delivery-id','DI-1','--candidate-commit',self.b,reject=True)
        args = ('accept-revision','--expected-sha256',c.token)
        self.cli(*args,data=dict(req,candidateCommit=self.b),reject=True)
        self.cli(*args,data=dict(req,authority=c.authority(c.document['deliveries'][0]['acceptanceSha256'],self.owner)),reject=True)
        self.cli('accept-revision','--expected-sha256','0'*64,data=req,reject=True)
        ref = c.document['deliveries'][0]['reviewEvidence'][0]
        (c.repo / ref['path']).write_text('changed review')
        self.cli(*args,data=req,reject=True)

    def test_unpinned_replacement_cannot_approve_changed_bytes(self):
        self.prepare(False)
        self.git('replace',self.b,self.a)
        self.cli('approvals','--delivery-id','DI-1','--candidate-commit',self.b,reject=True)

    def test_review_only_source_read_from_selected_commit(self):
        import hashlib
        extra = dict(path='design.md', sha256=hashlib.sha256(b'design v1').hexdigest())
        c = self.prepare(extra=extra)
        (c.repo / 'design.md').write_text('later draft')
        self.cli('accept-revision','--expected-sha256',c.token,data=self.request())

    def test_restored_file_was_absent_at_review(self):
        c = self.prepare(extra={'path':'retired.py','absent':True})
        (c.repo / 'retired.py').write_text('later code')
        self.cli('accept-revision','--expected-sha256',c.token,data=self.request())

    def test_missing_in_checkout_cannot_prove_absence_in_revision(self):
        c = self.prepare(False, extra={'path':'retired.py','absent':True})
        self.git('restore','--source='+self.a,'--staged','--worktree','app.py')
        (c.repo/'retired.py').write_text('present in selected commit')
        self.git('add','retired.py')
        self.git('commit','-qm','Unreviewed tree')
        self.a = self.git('rev-parse','HEAD')
        (c.repo/'retired.py').unlink()
        (c.repo/'app.py').write_text('later checkout')
        self.cli('accept-revision','--expected-sha256',c.token,data=self.request(),reject=True)

    def test_accepted_revision_survives_unrelated_checkout_failure(self):
        from unittest.mock import patch
        c = self.prepare()
        self.cli('accept-revision', '--expected-sha256', c.token, data=self.request())
        verify = stories.verify_evidence

        def stale_sibling(repo, document, *, cache=None, live_id=None):
            if live_id is None:
                raise stories.StoryError('Evidence changed: unrelated.py.')
            return verify(repo, document, cache=cache, live_id=live_id)

        with patch.object(stories, 'verify_evidence', stale_sibling):
            board = stories.project_story_board(c.repo)
            self.assertFalse(board['valid'])
            self.assertEqual(board['deliveries'][0]['acceptedRevision'], self.a)
            self.assertEqual(board['approvals']['deliveries'], [])
