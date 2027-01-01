"""One protocol for tools unknown at packaging time."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import aim_stories as ledger
from aim_byob_connected import connected


class Connected(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.scope = dict(connection='workshop', source='west', capabilities=[
            'read', 'list', 'comment', 'create', 'transition', 'update'])
        self.row = dict(id=45, title='Wind', body='Keep the sail', revision='v1', state='Queue',
                        url='https://work.example/items/45')
        self.config = dict(origin='https://work.example', samples=[self.row],
                           statusMapping={'backlog': 'Queue', 'in_progress': 'Working', 'done': 'Sent'})
        self.ready = dict(persona='Sailor', need='View wind', benefit='Stay safe', priority=1,
                          acceptanceCriteria=[dict(id='AC-1', text='Wind is shown.')])
        for method in ('get_item','list_items','apply_action','_target'):
            block = patch('aim_byob_remote.'+method, side_effect=AssertionError('legacy transport'))
            block.start()
            self.addCleanup(block.stop)

    def call(self, op, **args):
        return connected(self.repo, dict(self.scope, op=op, **args))

    def apply(self, op, **args):
        return self.call(op, apply=self.call(op, **args)['previewSha256'], **args)

    def setup_link(self):
        self.apply('discover', **self.config)
        sid = self.apply('pull', row=self.row, requirements=self.ready)['storyId']
        return sid

    def test_unknown_tool_create_verify_then_pull_without_legacy_code(self):
        import aim_byob
        self.setup_link()
        doc, sha = ledger.load(self.repo)
        sid = 'US-LOCAL'
        local = dict(self.ready, title='Sail', id=sid, epicId=doc['epics'][0]['id'], status='ready')
        ledger.execute(self.repo, 'import', dict(stories=[local]), sha)
        result = self.apply('create', storyId=sid)
        self.assertTrue(result['dispatch'])
        action = result['action']
        self.assertIn(action['marker'], action['body'])
        self.assertFalse(self.call('create', storyId=sid)['dispatch'])
        with patch('aim_byob_remote._target'), self.assertRaisesRegex(ValueError, 'pending'):
            aim_byob.sync(self.repo, 'create', provider='github', source='a/b', story_id=sid, connector=True)
        row = dict(self.row, id=99, url='https://work.example/items/99',
                   title=action['title'], body=action['body'])
        with self.assertRaisesRegex(ValueError, 'pending'):
            self.apply('pull', row=row)
        with self.assertRaises(ValueError):
            self.call('verify', row=dict(row, body='wrong'), operationId=result['operationId'])
        # Block editors can expand the generated task list to separate paragraphs.
        expanded = row['body'].replace('\n- [ ] ', '\n\n- [ ] ')
        with self.assertRaises(ValueError):
            self.call('verify', row=dict(row, body=expanded.replace('Wind is shown.', 'Wind is hidden.')),
                      operationId=result['operationId'])
        row = dict(row, body=expanded)
        verified = self.call('verify', row=row, operationId=result['operationId'])
        self.assertEqual(verified['storyId'],sid)
        self.assertFalse(self.call('pull', row=row)['changed'])
        self.assertEqual(len(ledger.load(self.repo)[0]['stories']),2)

    def test_discovery_ambiguity_and_missing_rights_do_not_dispatch(self):
        row = dict(self.row, name='Option A', subject='Option B')
        del row['title']
        result = self.call('discover', samples=[row], origin=self.config['origin'])
        self.assertFalse(result['ready'])
        self.assertEqual(result['ambiguous']['title'],['name','subject'])
        self.assertFalse((self.repo/'.aim').exists())
        self.apply('discover', samples=[row], mapping={'title':'subject'}, capabilities=['read'],
                   origin=self.config['origin'])
        sid = self.apply('pull', row=row)['storyId']
        self.assertFalse(self.call('comment', row=row, storyId=sid, summary='No grant')['dispatch'])
        self.assertEqual(self.call('status')['available'], ['read'])

    def test_scoped_discovery_readonly_and_board(self):
        p = self.call('discover', **self.config)
        self.assertFalse((self.repo / '.aim').exists())
        self.call('discover', apply=p['previewSha256'], **self.config)
        self.assertEqual(self.call('list', rows=[self.row])['items'][0]['uid'], '45')
        self.assertEqual(self.call('read', row=self.row)['item']['title'], 'Wind')
        sid = self.apply('pull', row=self.row)['storyId']
        self.assertFalse(self.call('pull', row=self.row)['changed'])
        link = ledger.board_summary(self.repo)['stories'][0]['backlogSource']
        self.assertEqual((link['connection'],link['origin']),('workshop',self.config['origin']))
        self.scope['capabilities'] = ['read']
        self.assertFalse(self.call('push', row=self.row, storyId=sid)['dispatch'])
        with self.assertRaises(ValueError):
            self.call('list', rows=[])
        self.scope.update(connection='other')
        self.apply('discover', **self.config)
        self.assertNotEqual(self.apply('pull', row=self.row)['storyId'],sid)

    def test_transition_replay_and_confirmation(self):
        sid = self.setup_link()
        ledger.execute(self.repo,'move',dict(storyIds=[sid],column='in_progress'),ledger.load(self.repo)[1])
        request = dict(row=self.row, storyId=sid)
        preview = self.call('push', **request)
        self.assertFalse(preview['dispatch'])
        with self.assertRaisesRegex(ValueError, 'Stale'):
            self.call('push', storyId=sid, row=dict(self.row, revision='v2'), apply=preview['previewSha256'])
        result = self.apply('push', **request)
        self.assertEqual(result['action']['state'],'Working')
        self.assertTrue(result['dispatch'])
        self.assertFalse(self.call('push', **request)['dispatch'])
        for bad in (self.row,dict(self.row, id=60,state='Working'),dict(self.row,body='Changed',state='Working')):
            with self.assertRaises(ValueError):
                self.call('verify', row=bad, operationId=result['operationId'])
        changed = dict(self.row,state='Working',revision='v2')
        verify = dict(row=changed, operationId=result['operationId'])
        self.assertTrue(self.call('verify', **verify)['verified'])
        self.assertTrue(self.call('verify', **verify)['verified'])
        with self.assertRaises(ValueError):
            self.call('verify', row=self.row, operationId=result['operationId'])
        self.assertIsNone(self.call('push', row=changed, storyId=sid)['action'])
        with self.assertRaises(ValueError):
            self.call('update', row=changed,storyId=sid,title='Other',body='B')

    def test_existing_link_cannot_be_duplicated_across_interfaces(self):
        import aim_byob
        sid = self.setup_link()
        document, _ = ledger.load(self.repo)
        link = document['backlogLinks'][0]
        legacy = dict(aim_byob.pick(link, aim_byob.SNAPSHOT), provider='github')
        with self.assertRaisesRegex(ValueError, 'existing link'):
            aim_byob.find_link(document, legacy)
        with self.assertRaisesRegex(ValueError, 'existing link'):
            aim_byob.find_link(dict(backlogLinks=[legacy]), link)
        with self.assertRaisesRegex(ValueError, 'connected operation'):
            aim_byob.sync(self.repo, 'push', story_id=sid)

    def test_cancel_creation_requires_complete_absence_of_marker(self):
        self.setup_link()
        document, token = ledger.load(self.repo)
        story = dict(self.ready, title='New', id='US-NEW', epicId=document['epics'][0]['id'], status='ready')
        ledger.execute(self.repo, 'import', dict(stories=[story]), token)
        result = self.apply('create', storyId='US-NEW')
        request = dict(operationId=result['operationId'], reason='No write occurred.', notApplied=True)
        with self.assertRaises(ValueError):
            self.call('cancel', rows=[], **request)
        created = dict(self.row, id=48, body=result['action']['body'])
        with self.assertRaises(ValueError):
            self.call('cancel', rows=[created], complete=True, **request)
        self.apply('cancel', rows=[self.row], complete=True, **request)
        self.assertFalse(self.call('status')['pending'])

    def test_comment_confirmation_and_read_only_fallback(self):
        sid = self.setup_link()
        opts = dict(row=self.row,storyId=sid,summary='Checked')
        result = self.apply('comment', **opts)
        verify = dict(operationId=result['operationId'],row=self.row)
        with self.assertRaises(ValueError):
            self.call('verify',comments=['wrong'],**verify)
        self.assertTrue(self.call('verify',comments=[result['action']['body']],**verify)['verified'])
        self.assertFalse(self.call('comment',**opts)['dispatch'])
        self.scope['capabilities']=['read']
        self.assertFalse(self.call('comment',**dict(opts,summary='Next'))['dispatch'])

    def test_update_refreshes_the_original_draft(self):
        self.apply('discover',**self.config)
        sid = self.apply('pull',row=self.row)['storyId']
        result = self.apply('update',row=self.row,storyId=sid,title='Different',body='New text')
        row = dict(self.row,title='Different',body='New text',revision='v2')
        self.call('verify',row=row,operationId=result['operationId'])
        self.assertFalse(self.call('pull',row=row)['changed'])
        self.assertEqual(ledger.load(self.repo)[0]['stories'][0]['title'],'Different')

    def test_pending_write_can_be_reconciled_without_replaying(self):
        sid = self.setup_link()
        result = self.apply('update', row=self.row, storyId=sid, title='New', body='B', requirements=self.ready)
        with self.assertRaises(ValueError):
            ledger.execute(self.repo, 'move', dict(storyIds=[sid],column='in_progress'),ledger.load(self.repo)[1])
        request = dict(operationId=result['operationId'], reason='Provider denied the operation.', notApplied=True)
        with self.assertRaises(ValueError):
            self.call('cancel', row=dict(self.row,title='New', body='B'), **request)
        self.apply('cancel', row=self.row, **request)
        self.assertFalse(self.call('status')['pending'])
        ledger.execute(self.repo, 'move', dict(storyIds=[sid],column='in_progress'),ledger.load(self.repo)[1])

    def test_invalid_identity_and_changed_requirements(self):
        sid = self.setup_link()
        for bad in (dict(url='javascript:alert(1)'),dict(url='https://work.example@evil.example/'),
                    dict(id='99'),dict(body='changed')):
            with self.assertRaises(ValueError):
                self.call('push',row=dict(self.row,**bad),storyId=sid)
        with self.assertRaises(ValueError):
            self.call('read',row=self.row,tool='shell')
        with self.assertRaises(ValueError):
            self.call('discover',**dict(self.config,origin='https://user:pass@work.example'))

    def test_packaged_discovery(self):
        cmd = [sys.executable,'-SB',str(ROOT/'skills/agile-iteration-method/scripts/aim_byob.py'),
               'connected','--repo',str(self.repo)]
        proc = subprocess.run(cmd, input=json.dumps(dict(self.scope,op='discover',**self.config)),
                              text=True, capture_output=True, cwd=self.repo)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['mapping']['title'],'title')
