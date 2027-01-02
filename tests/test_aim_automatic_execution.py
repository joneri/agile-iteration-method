"""Operational choices use inspected work, never an owner-selected execution mode."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_aim_scheduling as scheduling
from aim_stories import execute

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'skills/agile-iteration-method/scripts'


class AutomaticHost(unittest.TestCase):
    setUp = scheduling.ScheduleTests.setUp
    call = scheduling.ScheduleTests.call
    prepare = scheduling.ScheduleTests.prepare
    orchestrate = scheduling.ScheduleTests.orchestrate
    capability = scheduling.ScheduleTests.capability
    evidence = scheduling.ScheduleTests.evidence
    delivery = scheduling.ScheduleTests.delivery
    decision = scheduling.ScheduleTests.decision
    cli = scheduling.ScheduleTests.cli

    def test_activate_binds_real_reader_before_scheduling_without_owner_setting(self):
        from aim_quality.coordination import pulse
        with patch.dict(os.environ, CODEX_THREAD_ID='coord', CODEX_APP_RUNTIME_CLI_PATH=sys.executable), \
                patch('aim_quality.host_execution.codex_turn', return_value={'id':'active'}) as read:
            self.prepare()
        read.assert_called_once_with('coord', 'coord')
        activation = self.delivery('VIEW')['orchestrationActivation']
        self.assertGreater(activation['hostExecution']['reserve'], 0)
        wave = pulse(self.repo, slots=2, delivery_ids=['DI-VIEW'], caller='coord', host={
            key: dict(available=['current','local'], resources={'current':[], 'local':[]})
            for key in ('FOREST', 'MAP', 'LIGHT')})
        self.assertEqual([r['execution']['mode'] for r in wave['ready']], ['local', 'local'])
        self.assertFalse(pulse(self.repo, slots=2, delivery_ids=['DI-VIEW'], caller='coord')['ready'])
        with self.assertRaisesRegex(ValueError, 'host observations'):
            scheduling.ScheduleTests.begin(self, 'FOREST')

    def test_failed_probe_cannot_activate_as_legacy(self):
        with patch.dict(os.environ, CODEX_THREAD_ID='coord', CODEX_APP_RUNTIME_CLI_PATH=sys.executable), \
                patch('aim_quality.host_execution.codex_turn', side_effect=ValueError('unverified')):
            with self.assertRaisesRegex(ValueError, 'unverified'):
                self.prepare()
        self.assertNotIn('orchestrationActivation', self.delivery('VIEW'))

    def test_codex_identity_and_missing_transport_cannot_skip_check(self):
        from aim_quality.host_execution import automatic_policy
        from uuid import uuid4

        session = str(uuid4())
        delivery = dict(executionPlan=dict(delegationAllowed=True, parallelBenefit='Independent',
                                           activities=[]))
        with patch.dict(os.environ, dict(CODEX_THREAD_ID=str(uuid4())), clear=True):
            with self.assertRaisesRegex(ValueError, 'coordinator'):
                automatic_policy(delivery, session)
            os.environ['CODEX_THREAD_ID'] = session
            with self.assertRaisesRegex(ValueError, 'Codex'):
                automatic_policy(delivery, session)

    def test_explicit_limits_do_not_suppress_probe_or_metering(self):
        original = self.call
        def priced(command, body):
            if command == 'plan':
                body['executionPlan']['modelPool'] = dict(version=1,
                    choices=[dict(id='worker',model='fixture',reasoningEffort='low')],
                    budget=dict(maxStarts=0,costLimit=dict(amount=20,unit='credits')))
            return original(command, body)
        self.call = priced
        with patch.dict(os.environ, CODEX_THREAD_ID='coord', CODEX_APP_RUNTIME_CLI_PATH=sys.executable), \
                patch('aim_quality.host_execution.codex_turn',return_value={'id':'active'}) as read:
            self.prepare(host_policy=dict(turns=100,reserve=1))
        read.assert_called_once_with('coord', 'coord')
        policy = self.delivery('VIEW')['orchestrationActivation']['hostExecution']
        self.assertTrue(policy['metered'])
        self.assertLess(policy['turns'], 100)
        self.assertGreater(policy['turns'] - policy['reserve'], 1)

    def test_legacy_coordinator_stays_compatible(self):
        with patch.dict(os.environ, {}, clear=True), patch('aim_quality.host_execution.codex_turn') as read:
            self.prepare()
        read.assert_not_called()
        self.assertNotIn('hostExecution', self.delivery('VIEW')['orchestrationActivation'])


class AutomaticStory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        ac = [dict(id='AC-SAVE', text='Reopen the correct amount.')]
        self.sid = 'US-FARE'
        story = dict(id=self.sid, epicId='EPIC-FARE', title='Ticket', status='ready',
                     persona='Rider', need='a ticket', benefit='travel', priority=1, acceptanceCriteria=ac)
        catalog = dict(intents=[dict(id='INT-A',statement='Travel')],
                       epics=[dict(id='EPIC-FARE',title='Fare',intentId='INT-A',outcome='Travel',acceptanceCriteria=ac)],
                       stories=[story])
        token = execute(self.repo, 'import', catalog, None)['storeSha256']
        self.token = execute(self.repo, 'move', dict(storyIds=[self.sid],column='in_progress'), token)['storeSha256']
        self.parts = [dict(id=k, paths=[k+'.py'], resources=[], verification=[check])
                      for k,check in [('price','Round price'),('ticket','Reopen ticket')]]
        self.data = dict(outcomes=[dict(id='INT-A', requirement='Ticket', paths=['price.py','ticket.py'])],
            coordinator=dict(session='coord',capability=scheduling.ScheduleTests.capability,permittedDecisions=['continue_bounded']),
            policy=dict(delegationAllowed=True, maxWorkers=2, checkpointAttemptBudget=4,
                        parallelBenefit='Two independent components'),
            stories=[dict(id=self.sid,outcomeId='INT-A',paths=['price.py','ticket.py'],
                          verification=['Reopen the saved fare'],parts=self.parts)],
            modelPool=dict(version=1, choices=[dict(id='worker',model='fixture',reasoningEffort='low')],
                           budget=dict(maxStarts=4,costLimit=dict(amount=8,unit='simulated'))),
            capacity=dict(slots=2, isolatedWorkers=True, independentReview=True, workerReserve=2, reviewReserve=1))

    def run_cli(self, script, *args, data=None, reject=False):
        command = [sys.executable, str(PACKAGE / (script+'.py')), '--repo', str(self.repo), *args]
        with tempfile.TemporaryDirectory() as work:
            if data is not None:
                path = Path(work)/'input.json'
                path.write_text(json.dumps(data))
                command += ['--plan-input' if script=='aim_route' else '--input', str(path)]
            result = subprocess.run(command, text=True,capture_output=True,timeout=15)
        if reject:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            return result.stderr
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)

    def activate(self, **opts):
        return self.run_cli('aim_orchestrate','activate','--expected-sha256',self.token,data=self.data,**opts)

    def test_preview_activate_claim_restart(self):
        route = self.run_cli('aim_route',data=self.data)
        self.assertEqual(route['execution']['mode'],'queue')
        self.assertNotIn('executionPlan',route)
        self.assertFalse((self.repo/'.aim/assignments').exists())
        started = self.activate()
        self.assertEqual(started['mode'],'queue')
        self.assertFalse(started['authorityGranted'])
        self.assertEqual(started['starts'],0)
        claimed = self.run_cli('aim_orchestrate','tasks',data=dict(id=self.sid,action='claim',slots=2))
        self.assertEqual(len(claimed['assignments']),2)
        resumed = self.run_cli('aim_route')
        self.assertIn(self.sid, resumed['assignmentStories'])
        self.assertEqual(self.activate()['starts'],2)
        self.data['capacity']['slots']=0
        self.assertEqual(self.run_cli('aim_route',data=self.data)['execution']['mode'],'resume')
        self.assertEqual(self.activate()['starts'],2)

    def test_single_writer_when_no_safe_or_worthwhile_split(self):
        import copy
        for change in ('single','serial','resource','unknown','authority','capacity','budget','review','shared','coupled'):
            original = copy.deepcopy(self.data)
            with self.subTest(change=change):
                parts = self.data['stories'][0]['parts']
                if change=='single': parts[:] = [dict(parts[0],paths=['price.py','ticket.py'])]
                if change=='serial': parts[1]['reads'] = ['price.py']
                if change=='resource': parts[0]['resources']=parts[1]['resources']=['gpu:0']
                if change=='unknown': del parts[0]['resources']
                if change=='authority': self.data['policy']['delegationAllowed']=False
                if change=='capacity': self.data['capacity']['slots']=1
                if change=='budget': self.data['modelPool']['budget']['costLimit']['amount']=6
                if change=='review': self.data['capacity']['independentReview']=False
                if change=='shared': parts[0]['paths'].append('ticket.py')
                if change=='coupled': parts[1]['verification']=parts[0]['verification']
                self.assertEqual(self.activate()['mode'],'current')
                self.assertFalse((self.repo/'.aim/assignments').exists())
            self.data=original

    def test_stale_authority_or_wider_writes_cannot_create(self):
        token=self.token
        self.token='0'*64
        self.activate(reject=True)
        self.token=token
        self.parts[0]['paths']=['secrets.txt']
        self.activate(reject=True)
        self.assertFalse((self.repo/'.aim/assignments').exists())


    def test_restart_without_parts_does_not_plan_over_live_work(self):
        self.activate()
        del self.data['stories'][0]['parts']
        route = self.run_cli('aim_route',data=self.data)
        self.assertNotIn('executionPlan',route)
        self.assertEqual(route['execution']['mode'],'resume')

    def test_preserve_behavior_cases_or_keep_one_writer(self):
        self.parts[0]['behaviorCases']=['Round price','Negative input']
        self.assertEqual(self.activate()['mode'],'current')
        del self.data['stories'][0]['parts']
        self.assertEqual(self.activate()['mode'],'current')
        self.assertEqual(self.run_cli('aim_route',data=self.data)['execution']['mode'],'current')

    def test_do_not_cross_intent_or_reuse_a_held_path_in_fallback(self):
        self.data['outcomes'][0]['id']=self.data['stories'][0]['outcomeId']='INT-OTHER'
        self.activate(reject=True)
        self.data['outcomes'][0]['id']=self.data['stories'][0]['outcomeId']='INT-A'
        self.activate()
        self.run_cli('aim_orchestrate','tasks',data=dict(id=self.sid,action='claim',slots=2))
        second = dict(json.loads((self.repo/'.aim/product-backlog.json').read_text())['stories'][0])
        second = {k:v for k,v in second.items() if k not in ('revision','work','originalAcceptanceCriteria')}
        second.update(id='US-OTHER',status='ready')
        token=execute(self.repo,'import',dict(stories=[second]),self.token)['storeSha256']
        self.token=execute(self.repo,'move',dict(storyIds=['US-OTHER'],column='in_progress'),token)['storeSha256']
        self.data['stories'][0]['id']='US-OTHER'
        self.data['capacity']['slots']=1
        self.assertEqual(self.activate()['mode'],'wait')

    def test_confirmed_stop_can_retry_without_resetting_allowance(self):
        self.activate()
        job=self.run_cli('aim_orchestrate','tasks',data=dict(id=self.sid,action='claim',slots=1))['assignments'][0]
        self.run_cli('aim_orchestrate','tasks',data=dict(id=self.sid,action='stop',ticket=job['ticket'],
                                                      reason='no product',session='first',cost=1))
        resume=self.activate()
        self.assertEqual(resume['cost'],'1')
        self.assertEqual(resume['states'][job['id']],'ready')
        next_jobs=self.run_cli('aim_orchestrate','tasks',data=dict(id=self.sid,action='claim',slots=2))['assignments']
        self.assertEqual(len(next_jobs),2)
        self.assertNotEqual(next_jobs[0]['ticket'],job['ticket'])
