"""Real Story transactions with provider snapshots. No external writes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import aim_stories as stories
import aim_byob as byob


class ByobTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.item = dict(provider='github', source='a/b', key='7', uid='99', title='Recover',
                         body='First line.\n- [ ] Keep order\n- [x] Retry', state='open',
                         revision='v1', url='https://github.com/a/b/issues/7')
        self.mapping = dict(persona='Buyer', need='Recover', benefit='Finish', priority=2,
                            acceptanceCriteria=[dict(id='AC-KEEP', text='Keep order')])

    def run_op(self, op='pull', item=None, apply=None, **kw):
        return byob.sync(self.repo, op, snapshot=self.item if item is None else item,
                         apply=apply, **kw)

    def commit(self, **kw):
        preview = self.run_op(**kw)
        return self.run_op(apply=preview['previewSha256'], **kw)

    def test_preview_stale_retry_and_board(self):
        plan = self.run_op()
        self.assertFalse((self.repo / '.aim').exists())
        self.item['revision'] = 'v2'
        with self.assertRaisesRegex(ValueError, 'Stale'):
            self.run_op(apply=plan['previewSha256'])
        result = self.commit()
        doc, sha = stories.load(self.repo)
        self.assertEqual(len(doc['stories']), 1)
        story = doc['stories'][0]
        self.assertEqual(story['status'], 'draft')
        self.assertEqual([x['text'] for x in story['acceptanceCriteria']], ['Keep order', 'Retry'])
        self.assertEqual(story['id'], result['storyId'])
        self.assertEqual(stories.board_summary(self.repo)['stories'][0]['backlogSource']['url'], self.item['url'])
        self.commit()
        self.assertEqual(stories.load(self.repo)[1], sha)
        self.item.update(title='Edited', revision='v3')
        self.commit()
        doc, sha = stories.load(self.repo)
        self.assertEqual([(s['title'], s['revision']) for s in doc['stories']], [('Edited', 2)])
        self.item.update(uid='100')
        with self.assertRaises(ValueError):
            self.commit()

    def test_refinement_and_active_work_survive_conflicts(self):
        sid = self.commit(mapping=self.mapping)['storyId']
        doc, sha = stories.load(self.repo)
        changed = dict(self.mapping, need='Local edit', status='ready', title='Recover',
                       epicId=doc['stories'][0]['epicId'], id=sid)
        sha = stories.execute(self.repo, 'refine', {'stories': [changed]}, sha)['storeSha256']
        with self.assertRaisesRegex(ValueError, 'Local requirements'):
            self.run_op('push')
        self.item.update(body='External edit')
        with self.assertRaises(ValueError):
            self.commit()
        self.assertEqual(stories.load(self.repo)[1], sha)
        self.commit(mapping=self.mapping)
        stories.execute(self.repo, 'move', dict(storyIds=[sid], column='in_progress'), stories.load(self.repo)[1])
        self.assertEqual(self.run_op('push')['action']['op'], 'comment')
        self.item.update(body='Changed again')
        for op in ('pull', 'push'):
            with self.assertRaises(ValueError):
                self.commit(op=op, **({'mapping': self.mapping} if op == 'pull' else {}))
        self.assertEqual(stories.board_summary(self.repo)['stories'][0]['column'], 'in_progress')

    def test_close_only_after_verified_finish(self):
        sid = self.commit(mapping=self.mapping)['storyId']
        (self.repo / 'cart.py').write_text('cart = True')
        proof = dict(author='writer', reviewer='reviewer', summary='Cart restored.',
                     sourcePaths=['cart.py'], criteria={sid+'/AC-KEEP': 'Same cart after reopen.'})
        def update(cmd, **values):
            stories.execute(self.repo, cmd, dict(storyIds=[sid], **values), stories.load(self.repo)[1])
        update('move', column='in_progress')
        self.assertFalse(self.run_op(mapping=self.mapping)['changed'])
        update('move', column='review', proof=proof)
        self.assertEqual(self.run_op('push')['action']['op'], 'comment')
        update('finish', decision='I accept the cart.')
        self.assertEqual(self.run_op('push')['action']['op'], 'close')
        self.item.update(state='closed')
        self.assertIsNone(self.run_op('push')['action'])

    def test_profile_reads_native_trello_snapshot_and_defaults(self):
        profile = (ROOT / 'aim.profile.yaml').read_text()
        (self.repo / 'aim.profile.yaml').write_text(profile + """
  backlog:
    provider: trello
    source: Abc12345
    statusMapping:
      backlog: Later
""")
        item = dict(provider='trello', source='Abc12345', key='a'*24, uid='a'*24, state='c'*24,
                    title='Cart', body='Restore', revision='v2', url='https://trello.com/c/Abc12345',
                    lists={'c'*24: 'Inbox', 'b'*24: 'Later'})
        self.commit(item=item)
        cmd = [sys.executable, str(ROOT / 'scripts/aim_byob.py'), 'push', '--snapshot', '-']
        p = subprocess.run(cmd, input=json.dumps(item), cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)['action']['state'], 'b'*24)

    def test_closed_issue_never_accepts_or_reopens(self):
        self.item['state'] = 'closed'
        self.commit(mapping=self.mapping)
        self.assertEqual(stories.load(self.repo)[0]['stories'][0]['status'], 'ready')
        with self.assertRaises(ValueError):
            self.run_op('push')

    def test_provider_identity_and_connector(self):
        self.commit()
        lid, target, uid = 'a'*24, 'b'*24, 'c'*24
        board = dict(id='board', shortLink='Abc12345', lists=[
            dict(objectId=lid, name='Later'), dict(objectId=target, name='Today')])
        card = dict(id='ari:card/'+uid, boardId='board', listId='ari:list/'+lid,
                    name='Recover', description='', lastActivityAt='v1', closed=False,
                    shortUrl='https://trello.com/c/AAaa2222')
        snapshot = dict(board=board, card=card)
        sid = self.commit(item=snapshot, mapping=self.mapping)['storyId']
        doc, sha = stories.load(self.repo)
        self.assertEqual(len(doc['stories']), 2)
        stories.execute(self.repo, 'move', dict(storyIds=[sid], column='in_progress'), sha)
        opts = dict(item=snapshot, status_mapping={'in_progress': 'Today'})
        action = self.commit(op='push', **opts)['action']
        self.assertEqual((action['op'], action['key'], action['state']), ('move', uid, target))
        card['listId'] = 'ari:list/'+target
        self.assertIsNone(self.run_op('push', **opts)['action'])
        card['boardId'] = 'elsewhere'
        with self.assertRaises(ValueError):
            self.run_op('pull', item=snapshot)

    def test_validate_snapshot_and_reject_misdirected_write(self):
        for inval in (dict(url='javascript:alert(1)'), dict(key='8'), dict(uid=''), dict(source='x/y')):
            with self.assertRaises(ValueError):
                self.run_op(item=dict(self.item, **inval))
        self.commit()
        with self.assertRaises(ValueError):
            self.run_op('push', item=dict(self.item, uid='100'))

    def test_local_publication_binds_even_when_github_normalizes_line_endings(self):
        sid = self.commit(mapping=self.mapping)['storyId']
        doc, sha = stories.load(self.repo)
        local = dict(self.mapping, title='Buy', id='US-BUY', status='ready',
                     epicId=doc['stories'][0]['epicId'])
        stories.execute(self.repo, 'import', dict(stories=[local]), sha)
        spec = dict(provider='github', source='a/b', story_id='US-BUY')
        plan = byob.sync(self.repo, 'create', **spec)
        remote = dict(self.item, key='8', uid='100', url='https://github.com/a/b/issues/8',
                      title='Buy', body=plan['action']['body'].replace('\n', '\r\n'))
        with patch.object(byob.remote, 'apply_action', return_value=remote) as send:
            byob.sync(self.repo, 'create', **spec, apply=plan['previewSha256'])
            send.assert_called_once()
            with self.assertRaisesRegex(ValueError, 'Already linked'):
                byob.sync(self.repo, 'create', **spec)
        self.assertEqual(self.run_op(item=remote)['storyId'], 'US-BUY')
        self.assertEqual(self.run_op()['storyId'], sid)

    def test_changed_preview_cannot_write_or_fall_back_to_cli(self):
        sid = self.commit(mapping=self.mapping)['storyId']
        with patch.object(byob.remote, 'get_item', return_value=self.item) as get, \
                patch.object(byob.remote, 'apply_action') as send:
            dispatch = self.commit(op='push')
            self.assertTrue(dispatch['dispatch'])
            self.assertFalse(dispatch['applied'])
            get.assert_not_called()
            plan = byob.sync(self.repo, 'push', story_id=sid)
            self.item.update(revision='v2')
            with self.assertRaisesRegex(ValueError, 'Stale'):
                byob.sync(self.repo, 'push', story_id=sid, apply=plan['previewSha256'])
            send.assert_not_called()

    def test_link_retains_full_long_title(self):
        self.item.update(title='A'*300)
        self.commit()
        doc, _ = stories.load(self.repo)
        self.assertEqual(len(doc['stories'][0]['title']), 240)
        self.assertEqual(doc['backlogLinks'][0]['title'], self.item['title'])

    def test_packaged_connector_works_outside_checkout(self):
        script = ROOT / 'skills/agile-iteration-method/scripts/aim_byob.py'
        def run(*extra):
            cmd = [sys.executable, '-S', str(script), 'pull', '--snapshot', '-', *extra]
            p = subprocess.run(cmd, input=json.dumps(self.item), cwd=self.repo, capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)
        self.assertTrue(run('--apply', run()['previewSha256'])['applied'])
        self.assertEqual(len(stories.load(self.repo)[0]['stories']), 1)
