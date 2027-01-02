"""Host observations are transient and grant no authority over a project."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from aim_quality.host_execution import choose


class HostChoiceTests(unittest.TestCase):
    def choice(self, available, needs=(), limits=(), delegation=True, **task):
        result = choose(dict(available=list(available), needs=list(needs), limits=list(limits)),
                        delegation=delegation, **task)
        self.assertFalse(result['authorityGranted'])
        self.assertFalse(result['launched'])
        return result['mode'], result['workspace']

    def test_two_adapter_vocabularies_choose_the_same_capability(self):
        # Simulated adapters translate their own tool names before calling AIM.
        for actual, vocabulary in [(['delegate'], {'delegate':'local'}),
                                   (['spawn_agent'], {'spawn_agent':'local'})]:
            with self.subTest(actual=actual):
                available = [vocabulary[name] for name in actual if name in vocabulary]
                self.assertEqual(self.choice(available + ['budget'], ['separate']), ('local','shared'))
                with self.assertRaises(ValueError):
                    self.choice(actual + ['budget'], ['separate'])

    def test_minimum_sufficient_mode_and_no_invented_support(self):
        modes = ['current', 'background', 'local', 'fork', 'shareHistory', 'budget']
        self.assertEqual(self.choice(modes), ('current', 'shared'))
        check = ['overlap', 'longCheck']
        self.assertEqual(self.choice(modes, check, read_only=True), ('background', 'shared'))
        self.assertEqual(self.choice(modes, check), ('local', 'shared'))
        self.assertEqual(self.choice(modes, check, review=True), ('local', 'shared'))
        self.assertEqual(self.choice(modes, check, delegation=False), ('current', 'shared'))
        self.assertEqual(self.choice(['current', 'local'], check), ('current', 'shared'))
        with self.assertRaisesRegex(ValueError, 'reviewer'):
            self.choice(['current', 'background', 'budget'], check, review=True)
        with self.assertRaisesRegex(ValueError, 'reviewer'):
            self.choice(modes, review=True, delegation=False)
        for available in ([], ['platform-name'], 'local', [True], None):
            with self.subTest(available=available), self.assertRaises(ValueError):
                choose(dict(available=available), delegation=True)

    def test_context_and_worktree_are_independent(self):
        host = ['local', 'fork', 'budget', 'shareHistory']
        needs = ['separate', 'history']
        self.assertEqual(self.choice(host, needs), ('fork', 'shared'))
        for role in [dict(review=True), dict(pinned=True)]:
            with self.assertRaises(ValueError):
                self.choice(host, needs, **role)
        with self.assertRaises(ValueError):
            self.choice(host[:-1], needs)
        with self.assertRaises(ValueError):
            self.choice(host, needs + ['isolatedFiles'])
        host.append('worktree')
        self.assertEqual(self.choice(host, needs + ['isolatedFiles']), ('fork', 'worktree'))
        with self.assertRaises(ValueError):
            self.choice(host, ['isolatedFiles'], review=True)
        with self.assertRaisesRegex(ValueError, 'sandbox'):
            self.choice(host, ['sandbox'])
        with self.assertRaisesRegex(ValueError, 'sequential'):
            self.choice(host, limits=['busyResource'])
        with self.assertRaisesRegex(ValueError, 'verification'):
            self.choice(host, limits=['missingProof'])
        with self.assertRaisesRegex(ValueError, 'Reconcile'):
            self.choice(host, limits=['unknownStart'])

    def test_remote_requires_all_conditions_and_no_sufficient_local_route(self):
        remote = ['remote', 'transfer', 'revision', 'return', 'budget']
        for missing in remote:
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                self.choice([c for c in remote if c != missing], ['separate'])
        with self.assertRaises(ValueError):
            self.choice(remote, ['separate'], delegation=False)
        self.assertEqual(self.choice(remote, ['separate']), ('remote', 'remote'))
        self.assertEqual(self.choice(remote + ['local'], ['separate']), ('local', 'shared'))
        self.assertEqual(self.choice(remote + ['current'], ['overlap']), ('current', 'shared'))


class VerifiedExecution(unittest.TestCase):
    def setUp(self):
        from aim_quality.host_execution import reserve
        self.delivery = dict(orchestrationActivation=dict(coordinatorSession='parent',
                             hostExecution=dict(turns=4, reserve=1)))
        self.run_record = dict(activityId='writer', scopeSha256='a'*64, session='child',
                               at='2027-01-02T11:00:00Z', attempt=1, status='running')
        reserve(self.delivery, self.run_record,
                dict(mode='local', workspace='shared', priorTurn='previous',resources=[]))
        self.marker = 'AIM ' + self.run_record['dispatchId'] + ' ' + 'b'*64
        self.sources = [dict(path='score.js',sha256='b'*64)]
        self.turn = dict(id='new',startedAt=1798891110,completedAt=1798891111,status='completed',
                         items=[dict(type='agentMessage',id='message',text=self.marker)])

    def test_return_is_a_new_host_turn_for_this_attempt_and_these_bytes(self):
        from unittest.mock import patch
        from aim_quality.host_execution import confirm_return, validate_run
        for patch_data in [dict(id='previous'),dict(startedAt=1),dict(status='interrupted'),dict(error='failed'),
                           dict(items=[]),dict(items=[dict(type='agentMessage',text='done')]),
                           dict(items=[dict(type='agentMessage',text=self.marker[:-1]+'c')])]:
            with self.subTest(patch_data=patch_data), patch('aim_quality.host_execution.codex_turn',
                    return_value=dict(self.turn,**patch_data)), self.assertRaises(ValueError):
                confirm_return(self.delivery,self.run_record,self.sources)
        with patch('aim_quality.host_execution.codex_turn',return_value=self.turn) as read:
            confirm_return(self.delivery,self.run_record,self.sources)
            read.assert_called_once_with('child','parent')
        self.run_record.update(status='completed',sourceBindings=self.sources)
        validate_run(self.delivery,self.run_record)
        self.run_record['sourceBindings'][0]['sha256']='e'*64
        with self.assertRaisesRegex(ValueError,'stale'):
            validate_run(self.delivery,self.run_record)

    def test_no_blanket_sandbox_or_shared_build_isolation(self):
        from aim_quality.host_execution import select
        self.delivery['executionPlan']=dict(delegationAllowed=True)
        for need in ['sandbox','buildConflict']:
            with self.assertRaises(ValueError):
                select(self.delivery,dict(kind='write'),{},dict(available=['local','worktree','sandbox'],needs=[need]))

    def test_local_port_in_use_holds_only_its_consumer(self):
        import socket
        from aim_quality.host_execution import check_resources
        with socket.socket() as active:
            active.bind(('127.0.0.1',0))
            active.listen()
            with self.assertRaisesRegex(ValueError,'port'):
                check_resources(['port:'+str(active.getsockname()[1])])
            check_resources(['gpu:0'])

    def test_metered_start_needs_real_closeout_headroom(self):
        from aim_quality.host_execution import check_meter
        policy=dict(turns=4,reserve=1,metered=True)
        for meter in [None,{},dict(allocation=dict(buffer='0',action='continue')),
                      dict(allocation=dict(buffer='2',action='reconcile'))]:
            with self.assertRaises(ValueError):
                check_meter(policy,meter)
