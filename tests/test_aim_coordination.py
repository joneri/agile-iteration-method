"""Exercise event delivery via the shipped CLI against a real Native store."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import test_aim_scheduling as scheduler
from aim_stories import FILE

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'skills/agile-iteration-method/scripts/aim_orchestrate.py'


class Events(unittest.TestCase):
    setUp = scheduler.ScheduleTests.setUp
    call = scheduler.ScheduleTests.call
    prepare = scheduler.ScheduleTests.prepare
    orchestrate = scheduler.ScheduleTests.orchestrate
    capability = scheduler.ScheduleTests.capability
    evidence = scheduler.ScheduleTests.evidence
    delivery = scheduler.ScheduleTests.delivery
    decision = scheduler.ScheduleTests.decision
    cli = scheduler.ScheduleTests.cli

    def run_cli(self, kind, *args, body=None, reject=None):
        before = (self.repo / FILE).read_bytes()
        result = subprocess.run([sys.executable, str(CLI), kind, '--repo', str(self.repo), *args],
                                input=json.dumps(body), capture_output=True, text=True, timeout=15)
        if reject:
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertRegex(json.loads(result.stderr)['error'], reject)
            self.assertEqual((self.repo / FILE).read_bytes(), before)
            return json.loads(result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('contentBase64', result.stdout)
        reply = json.loads(result.stdout)
        if kind in ('probe', 'coverage', 'scope'):
            self.assertEqual((self.repo / FILE).read_bytes(), before)
        else:
            self.token = reply['storeSha256']
        self.assertFalse(reply['authorityGranted'])
        return reply

    def pulse(self, *args):
        return self.run_cli('pulse', '--delivery-id', 'DI-VIEW', '--slots', '3', *args)

    def test_host_check_cannot_downgrade_after_failure(self):
        from aim_stories import dispatch_check
        self.prepare(host_policy=dict(turns=6, reserve=2))
        target = self.target()
        data = dict(actionKey='build-forest')
        request = {k:target[k] for k in ('deliveryId','activityId','session','coordinatorSession')}
        request.update(status='running', **data)
        with self.assertRaisesRegex(ValueError,'verification'):
            dispatch_check(self.repo, dict(request, host=dict(available=['local'], limits=['missingProof'])), self.token)
        self.send(target, 'start', data, reject='host observations')
        with self.assertRaisesRegex(ValueError, 'host observations'):
            self.call('activity',request)
        proof = [self.evidence('VIEW','resume')]
        self.call('orchestrate', dict(deliveryId='DI-VIEW', action='activate', coordinatorSession='coord',
            previousCoordinatorSession='coord',
            dispatchers=[dict(session='coord', capability=self.capability, evidence=proof)], evidence=proof))
        self.send(target, 'start', data, reject='host observations')
        self.assertFalse(self.pulse()['ready'])

    def test_timeout_cannot_release_a_running_child_or_erase_its_reservation(self):
        from unittest.mock import patch
        from aim_stories import validate_document
        self.prepare(host_policy=dict(turns=5,reserve=2))
        facts = dict(available=['local'],resources={'local':['gpu:0']},selected=['local','shared'])
        body = dict(deliveryId='DI-VIEW',activityId='FOREST',session='dev-FOREST',coordinatorSession='coord')
        with patch('aim_quality.host_execution.codex_turn',return_value=None):
            self.call('activity',dict(body,status='running',actionKey='build',host=facts))
        before=(self.repo / FILE).read_bytes()
        with patch('aim_quality.host_execution.codex_turn',return_value={'id':'still-working','status':'inProgress'}):
            with self.assertRaisesRegex(ValueError,'terminal Codex turn'):
                self.call('activity',dict(body,status='failed',reason='Timeout',attempt=1))
        self.assertEqual((self.repo / FILE).read_bytes(),before)
        state=json.loads(before)
        receipt=state['deliveries'][0]['activityReceipts'][0]
        del receipt['hostRun']
        with self.assertRaisesRegex(ValueError,'host reservation'):
            validate_document(state)

    def test_rejected_dispatch_can_recover_only_with_matching_host_history(self):
        from aim_quality.coordination import event_result
        from unittest.mock import patch
        self.prepare(host_policy=dict(turns=5,reserve=2))
        facts=dict(available=['local'],resources={'local':[]},selected=['local','shared'])
        target=self.target()
        with patch('aim_quality.host_execution.codex_turn',return_value=None):
            response=event_result(self.repo,dict(target,event='start',operationId='start-one',
                                  data=dict(actionKey='build',host=facts)),self.token)
            token=response['storeSha256']
            stop=dict(target,event='stopped',operationId='rejected-one',
                      data=dict(source='host',state='rejected',writerStopped=True,reason='Dispatch rejected'))
            with patch('aim_quality.host_execution.codex_turn',return_value=dict(id='new',status='inProgress')):
                with self.assertRaisesRegex(ValueError,'terminal Codex'):
                    event_result(self.repo,stop,token)
            self.assertEqual(event_result(self.repo,stop,token)['status'],'failed')

    def test_metered_policy_stays_on_direct_activity(self):
        self.prepare(host_policy=dict(turns=6,reserve=2,metered=True))
        facts=dict(available=['local','budget'],resources={'local':[]},selected=['local','shared'])
        self.send(self.target(), 'start', dict(actionKey='build',host=facts),reject='usage')
        with self.assertRaisesRegex(ValueError,'usage'):
            self.call('activity',dict(deliveryId='DI-VIEW',activityId='FOREST',session='dev-FOREST',
                      coordinatorSession='coord',status='running',actionKey='build',host=facts))

    def test_real_target_is_rechecked_before_a_worktree_start(self):
        from aim_stories import dispatch_check
        from test_aim_isolation import init
        from unittest.mock import patch
        self.prepare(host_policy=dict(turns=6,reserve=2))
        init(self.repo)
        target=self.target()
        request = {k:target[k] for k in ('deliveryId','activityId','session','coordinatorSession')}
        host=dict(available=['local','worktree'], needs=['isolatedFiles'], resources={'local':[]})
        request.update(status='running',actionKey='build-forest',host=host)
        with patch('aim_quality.host_execution.codex_turn',return_value=None):
            preview = dispatch_check(self.repo, request,self.token)
            self.assertEqual(preview['execution']['workspace'],'worktree')
            self.assertFalse(preview['execution']['launched'])
            host['selected']=['local','worktree']
            (self.repo/'a').write_text('preserve')
            with self.assertRaisesRegex(ValueError, 'Git target'):
                self.call('activity',request)
            host['available'].remove('worktree')
            with self.assertRaisesRegex(ValueError,'isolation'):
                self.call('activity',request)
            host['needs']=[]
            with self.assertRaisesRegex(ValueError,'selection'):
                self.call('activity',request)
            host['selected']=['local','shared']
            self.call('activity',request)
            with self.assertRaisesRegex(ValueError,'occupied'):
                self.call('activity',dict(request,activityId='MAP',actionKey='build-map'))

    def test_resource_and_turn_reservations_are_shared_by_the_wave(self):
        self.prepare(host_policy=dict(turns=4, reserve=1))
        host = {k:dict(available=['local'],resources={'local':['gpu:0']}) for k in ['FOREST','MAP','LIGHT']}
        host['LIGHT']['resources']['local']=['gpu:1']
        def wave():
            return self.pulse('--session','coord','--host',json.dumps(host))
        result=wave()
        self.assertEqual([r['activityId'] for r in result['ready']],['FOREST','LIGHT'])
        self.assertTrue(any('gpu:0' in r['reason'] for r in result['waiting']))
        host['MAP']['resources']['local']=[]
        self.assertEqual(len(wave()['ready']),2)
        self.assertTrue(any('reserve' in r['reason'] for r in wave()['waiting']))
        host['LIGHT'].update(available=['current','local'], needs=['overlap'])
        host['LIGHT']['resources']['current']=[]
        self.assertEqual(wave()['ready'][-1]['execution']['mode'],'current')

    def test_live_host_projection_uses_only_supported_assignments(self):
        self.prepare(host_policy=dict(turns=6,reserve=2))
        before = (self.repo / FILE).read_bytes()
        facts = dict(FOREST=dict(available=['current', 'local'],resources={'current':[],'local':[]}),
                     MAP=dict(available=['local','current'], resources={'local':[],'current':[]}, needs=['overlap']),
                     LIGHT=dict(available=['local', 'budget'], limits=['busyResource']))
        def wave():
            return self.pulse('--session', 'coord', '--host', json.dumps(facts))
        result = wave()
        self.assertEqual({r['activityId']:r['execution']['mode'] for r in result['ready']},
                         {'FOREST':'current', 'MAP':'local'})
        self.assertTrue(any('shared resource' in r['reason'] for r in result['waiting']))
        self.assertNotIn('EXPORT', [r['activityId'] for r in result['ready']])
        facts['MAP']['available'] = ['current']
        self.assertEqual([r['activityId'] for r in wave()['ready']], ['FOREST'])
        del facts['FOREST']
        fallback = wave()['ready'][0]['execution']
        self.assertEqual(fallback['mode'], 'current')
        self.assertIn('sequential', fallback['reason'])
        self.assertEqual(before, (self.repo / FILE).read_bytes())
        start = dict(actionKey='build-map', host=dict(facts['MAP'], selected=['current','shared']))
        self.send(dict(self.target('MAP'),session='coord'),'start',start,reject='Codex')

    def probe(self, identifiers, actual, path='trees.py'):
        cases = [dict(id=k, method='Open the saved view', expected='visible', observed=actual)
                 for k in identifiers]
        result = self.run_cli('probe', body=dict(sourcePaths=[path], cases=cases))
        return result['evidence']

    def test_multiple_ready_activities_get_distinct_models_under_one_approved_budget(self):
        from test_aim_routing import config, PAIRS
        pool = config()['pool']
        original = self.call
        def with_pool(command, body):
            if command == 'plan':
                body['executionPlan']['modelPool'] = pool
            return original(command, body)
        self.call = with_pool
        self.prepare(automatic=True)
        self.call = original
        routing = self.repo/'selection.json'
        spec = dict(deliveryId='DI-VIEW', scopeSha256=self.delivery('VIEW')['scopeSha256'],
                    activities={'work-'+str(i+1):dict(scope='export',work=work,risk='normal')
                                for i,work in enumerate(['bounded','visual','integration'])}, available=PAIRS)
        def route(data):
            routing.write_text(json.dumps(data))
            return self.pulse('--session','coord','--routing',str(routing))
        before = self.token
        wave = route(spec)
        picks = {row['activityId']:row['modelAdvice']['pair'] for row in wave['ready']}
        self.assertEqual(picks, {'work-1':PAIRS[0],'work-2':PAIRS[1],'work-3':PAIRS[2]})
        meter=self.repo/'usage.json'
        samples=[dict(role=r,session=s,turn='one',model='demo',inputTokens=10,
                      cachedInputTokens=0,outputTokens=0) for r,s in [('coordination','coord'),('handoff','fixture')]]
        usage=dict(rates={'demo':[1000000,0,0]},unit='credits',asOf='example',budgets=dict(total=100),
                   allocation=dict(reviewReserve=30,buffer=5,outstanding={}),samples=samples)
        meter.write_text(json.dumps(usage))
        prices={str(i):dict(amount=20,unit='credits') for i in range(4)}
        routing.write_text(json.dumps(dict(spec,estimates=prices)))
        priced=self.pulse('--session','coord','--usage',str(meter),'--routing',str(routing))
        self.assertEqual(len(priced['ready']),2)
        self.assertTrue(any('reserve' in w['reason'] for w in priced['waiting']))
        row=priced['ready'][0]
        start=dict(self.target(row['activityId']),event='start',operationId='paid-start',
                   data=dict(actionKey=row['actionKey'],modelSelection=row['modelSelection']))
        samples[0]['inputTokens']=45
        meter.write_text(json.dumps(usage))
        self.run_cli('event','--usage',str(meter),'--expected-sha256',self.token,
                     body=start,reject='reserve')
        self.assertEqual(before,self.token)
        without_visual = route(dict(spec,available=[PAIRS[0],PAIRS[2]]))
        self.assertEqual(len(without_visual['ready']),2)
        self.assertFalse(route(dict(spec,scopeSha256='a'*64))['ready'])
        pinned = route(dict(spec,only=PAIRS[3],current=PAIRS[3]))
        self.assertEqual([row['modelAdvice']['pair'] for row in pinned['ready']],[PAIRS[3]]*3)
        self.assertEqual(before,self.token)
        routing.write_text(json.dumps(dict(spec,estimates=prices)))
        samples[0]['inputTokens']=10
        meter.write_text(json.dumps(usage))
        paid=self.run_cli('event','--usage',str(meter),'--expected-sha256',self.token,body=start)
        self.assertEqual(paid['launchSettings']['model'],picks[start['activityId']]['model'])
        # A lost response cannot turn a later low balance into a new start.
        retry=self.run_cli('event','--usage',str(meter),'--expected-sha256',before,body=start)
        self.assertTrue(retry['idempotent'])
        self.assertEqual(len(self.delivery('VIEW')['activityReceipts']),1)
        incomplete = self.pulse('--session','coord','--usage',str(meter),'--routing',str(routing))
        self.assertFalse(incomplete['ready'])
        self.assertEqual(incomplete['usage']['allocation']['action'], 'reconcile')
        self.assertNotIn('wait', incomplete)
        samples.append(dict(samples[0],role='development',session=start['session'],inputTokens=3))
        usage['allocation']['outstanding'][start['session']]=dict(role='development',remaining=17)
        meter.write_text(json.dumps(usage))
        self.assertEqual(len(self.pulse('--session','coord','--usage',str(meter),'--routing',str(routing))['ready']),1)
        usage['allocation']['outstanding'][start['session']]['remaining']=1
        meter.write_text(json.dumps(usage))
        self.assertEqual(len(self.pulse('--session','coord','--usage',str(meter),'--routing',str(routing))['ready']),2)
        for row in wave['ready']:
            if row['activityId']==start['activityId']:
                continue
            receipt=self.send(self.target(row['activityId']),'start',dict(
                actionKey=row['actionKey'], modelSelection=row['modelSelection']))
            self.assertEqual(receipt['launchSettings']['model'],picks[row['activityId']]['model'])
        self.assertEqual(self.pulse()['deliveries'][0]['childAllowance']['remainingStarts'],1)

    def test_relay_does_not_schedule_or_wake_a_second_coordinator(self):
        self.prepare(automatic=True)
        before=self.token
        lead=self.pulse('--session','coord')
        self.assertTrue(lead['ready'])
        relay=self.pulse('--session','parent')
        self.assertEqual(relay['relayOnly'],['DI-VIEW'])
        self.assertFalse(relay['ready'])
        self.assertNotIn('wait',relay)
        self.assertEqual(before,self.token)
        self.run_cli('event','--session','parent',body=dict(coordinatorSession='coord'),reject='active coordinator')
        self.send(self.target('work-1'),'start',dict(actionKey='build'))
        rate=self.repo/'telemetry.json'
        rows=[dict(role='coordination',session='coord',turn='1',inputTokens=100,
                   cachedInputTokens=0,outputTokens=5,model='m')]
        def meter():
            rate.write_text(json.dumps(dict(unit='credits',asOf='demo',rates={'m':[1,1,1]},samples=rows)))
            return self.pulse('--session','coord','--usage',str(rate))['usage']
        result=meter()
        self.assertIsNone(result['total']['estimated'])
        self.assertIn('handoff:missing_counters',result['signals'])
        self.assertIn('development:missing_counters',result['signals'])
        rows.extend([dict(rows[0],role='handoff',session='fixture'),
                     dict(rows[0],role='development',session=self.target('work-1')['session'])])
        self.assertEqual(meter()['total']['estimated'],'0.000315')

    def test_declared_modes_cannot_all_pass_on_one_repeated_observation(self):
        self.prepare(automatic=True, axes={'mode':['print','screen'], 'state':['new','saved']})
        a = self.target('work-1')
        cases = self.pulse()['ready'][0]['behaviorCases']
        self.assertEqual(len(cases), 4)
        self.assertEqual(len(set(cases)), 4)
        self.send(a, 'start', dict(actionKey='build'))
        (self.repo/'trees.py').write_text('product')
        core = dict(sourcePaths=['trees.py'], selfCheck=dict(method='Print', observed='All pass'))
        self.send(a, 'core', core, reject='behavior')
        partial = self.probe(cases[:2], 'visible')
        self.send(a, 'core', dict(core, evidence=[partial]), reject='screen')
        passing = self.probe(cases, 'visible')
        (self.repo/'trees.py').write_text('other product')
        self.send(a, 'core', dict(core,evidence=[passing]), reject='behavior|stale')
        (self.repo/'trees.py').write_text('product')
        self.send(a, 'core', dict(core,evidence=[passing]))

    def test_subset_returns_all_open_cases_to_same_writer_without_review_or_retry(self):
        self.prepare(automatic=True, axes={'mode':['print','screen'], 'n':list('12345')})
        target = self.target('work-1')
        cases = self.send(target,'start',dict(actionKey='build'))['behaviorCases']
        self.assertEqual(len(cases),10)
        (self.repo/'trees.py').write_text('order')
        partial = self.probe(cases[:6], 'visible')
        body = dict(sourcePaths=['trees.py'], evidence=[partial])
        first = self.run_cli('coverage',body=dict(body,behaviorCases=cases[:6]),reject='6/10')
        scoped = self.run_cli('coverage',body=dict(body,deliveryId='DI-VIEW',activityId='work-1'),reject='6/10')
        self.assertEqual(first, scoped)
        self.assertEqual([v['id'] for v in first['coverage']['missing']],cases[6:])
        self.assertEqual(first['target']['session'],target['session'])
        self.assertFalse(first['reviewReady'])
        core = dict(body,selfCheck=dict(method='Print',observed='Checked'))
        failed = self.send(target,'core', core, reject='6/10')
        self.assertEqual(failed['nextAction'],'return_to_writer')
        self.assertEqual(failed['target'],first['target'])
        self.assertEqual(self.pulse()['running'][0]['waitFor'],'writer_self_check')
        self.assertFalse(self.delivery('VIEW').get('coreCheckpoints'))
        rest = self.probe(cases[6:], 'visible')
        result = self.send(target, 'core', dict(core,evidence=[partial,rest]))
        self.assertEqual(result['stage'],'independent_core_review')
        self.assertEqual(len(self.delivery('VIEW')['activityReceipts']),1)

    def test_scope_uses_the_real_checkout_even_when_the_writer_omits_a_file(self):
        self.prepare()
        def git(*args):
            subprocess.run(['git', *args], cwd=self.repo, check=True, capture_output=True)
        git('init', '-q')
        (self.repo/'skin.css').write_text('original')
        git('add', 'skin.css')
        git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.org', 'commit', '-qm', 'base')
        (self.repo/'personal.txt').write_text('preexisting')
        a, b = self.target(), self.target('MAP')
        self.send(a, 'start', dict(actionKey='build'))
        self.send(b, 'start', dict(actionKey='map'))
        (self.repo/'trees.py').write_text('trees')
        (self.repo/'map.py').write_text('neighbor')
        (self.repo/'skin.css').write_text('forgotten')
        git('add', 'skin.css')
        core = dict(sourcePaths=['trees.py'], selfCheck=dict(method='Open', observed='trees'))
        self.send(a, 'core', core, reject='skin.css')
        self.assertEqual(self.pulse()['running'][0]['writeScope']['outside'], ['skin.css'])
        self.assertEqual((self.repo/'skin.css').read_text(), 'forgotten')
        git('restore', '--staged', 'skin.css')
        (self.repo/'skin.css').write_text('original')
        checked = self.send(a, 'core', core)
        self.send(a, 'verdict', dict(checkpointSha256=checked['checkpointSha256'],
                  reviewer=dict(session='peer', id='peer'), findings=[],
                  outcomeAssessment=dict(status='met', summary='View works')))
        (self.repo/'extra.py').write_text('unlisted')
        done = dict(sourcePaths=['trees.py'], evidence=[self.evidence('VIEW','final')])
        self.send(a, 'done', done, reject='extra.py')
        self.assertEqual((self.repo/'personal.txt').read_text(), 'preexisting')
        self.assertEqual((self.repo/'map.py').read_text(), 'neighbor')

    def test_idle_pulse_waits_locally_then_wakes_on_real_change(self):
        import time
        self.prepare()
        a = self.target()
        self.send(a, 'start', dict(actionKey='build'))
        args = ['--delivery-id', 'DI-VIEW', '--slots', '0']
        wave = self.run_cli('pulse', *args)
        self.assertEqual(wave['wait']['action'], 'wait_for_event')
        args += ['--since', wave['cursor'], '--wait-seconds']
        start = time.monotonic()
        idle = self.run_cli('pulse', *args, '0.25')
        self.assertGreaterEqual(time.monotonic()-start, .24)
        self.assertTrue(idle['timedOut'])
        self.assertFalse(idle['changed'])
        with subprocess.Popen([sys.executable, str(CLI), 'pulse', '--repo', str(self.repo),
                               *args, '5'], stdout=subprocess.PIPE, text=True) as listener:
            time.sleep(.15)
            self.send(a, 'stopped', dict(source='host', state='failed', writerStopped=True, reason='Ended'))
            result = json.loads(listener.communicate(timeout=3)[0])
        self.assertTrue(result['changed'])
        self.assertFalse(result['running'])
        self.assertEqual(result['storeSha256'], self.token)

    def target(self, key='FOREST'):
        return dict(deliveryId='DI-VIEW', activityId=key, scopeSha256=self.delivery('VIEW')['scopeSha256'],
                    coordinatorSession='coord', session='dev-'+key, attempt=1)

    def send(self, target, event, data, *, old=None, op=None, reject=None):
        body = dict(target, operationId=op or event+'-'+target['activityId'], event=event, data=data)
        return self.run_cli('event', '--expected-sha256', old or self.token, body=body, reject=reject)

    def test_pulse_reservations_are_not_confirmations(self):
        from aim_stories import now, project_story_board
        self.prepare()
        a, b = self.target(), self.target("MAP")
        self.send(a, "start", dict(actionKey="build-forest"))
        self.send(b, "start", dict(actionKey="build-map"))
        rows = self.pulse()["running"]
        self.assertEqual([r["liveness"]["status"] for r in rows], ["unknown", "unknown"])
        beat = dict(source="worker", observedAt=now())
        self.send(a, "heartbeat", dict(beat, agentId="unverified"), reject="host")
        self.send(a, "heartbeat", dict(beat, observedAt="2099-01-01T00:00:00Z"), reject="fresh")
        self.send(a, "heartbeat", beat)
        self.assertTrue(self.send(a, "heartbeat", beat)["idempotent"])
        self.assertEqual([r["liveness"]["status"] for r in self.pulse()["running"]], ["working", "unknown"])
        report = project_story_board(self.repo)["activityReport"]
        self.assertEqual(report["active"], dict(agents=None, activities=1, deliveries=1, stories=1))
        self.assertEqual(report["stories"]["US-MAP"]["status"], "unknown")
        self.assertEqual(report["stories"]["US-LIGHT"]["status"], "queued")
        self.assertEqual(report["stories"]["US-FOREST"]["status"], "working")

    def test_stop_requires_exact_host_confirmation_retains_sibling_and_retries(self):
        self.prepare()
        a, b = self.target(), self.target('MAP')
        start = self.send(a, 'start', dict(actionKey='build-forest'))
        self.assertEqual(start['target'], a)
        self.send(b, 'start', dict(actionKey='build-map'))
        wave = self.pulse()
        self.assertEqual(len(wave['running']), 2)
        self.assertEqual([w['activityId'] for w in wave['ready']], ['LIGHT'])
        self.assertFalse(self.pulse('--since', wave['cursor'])['changed'])
        old = self.token
        stop = dict(source='host', state='cancelled', writerStopped=True, reason='Host confirmed termination')
        for patch in (dict(session='wrong'), dict(attempt=2), dict(coordinatorSession='other'),
                      dict(scopeSha256='a'*64), dict(activityId='LIGHT'), dict(attempt=True)):
            self.send(dict(a, **patch), 'stopped', stop, reject='target|attempt|coordinator|scope')
        for patch in (dict(source='clock'), dict(state='silent'), dict(writerStopped=False)):
            self.send(a, 'stopped', dict(stop, **patch), reject='host')
        self.send(a, 'stopped', stop)
        self.assertTrue(self.send(a, 'stopped', stop, old=old)['idempotent'])
        self.send(a, 'stopped', dict(stop, reason='other'), reject='different input')
        self.send(b, 'stopped', stop, old=old, reject='Stale')
        self.assertEqual([r['status'] for r in self.delivery('VIEW')['activityReceipts']], ['failed','running'])
        self.assertTrue(self.pulse('--since', wave['cursor'])['changed'])
        retry = dict(a, attempt=2, session='new-dev')
        self.send(retry, 'start', dict(actionKey='retry-forest'), op='retry')
        self.send(a, 'stopped', stop, op='late-stop', reject='attempt|target')
        self.assertEqual(self.delivery('VIEW')['activityReceipts'][-1]['status'], 'running')

    def test_self_check_review_correction_expansion_and_completion(self):
        from aim_stories import now, project_story_board
        self.prepare()
        a = self.target()
        self.send(a, 'start', dict(actionKey='build-forest'))
        self.send(a, "heartbeat", dict(source="worker", observedAt=now()))
        (self.repo/'trees.py').write_text('first view')
        core = dict(sourcePaths=['trees.py'], selfCheck=dict(method='Walk trail', observed='Ten passes'))
        self.send(a, 'core', dict(core, selfCheck={}), reject='method, observed')
        result = self.send(a, 'core', core)
        self.assertEqual(result['stage'], 'independent_core_review')
        self.assertEqual(self.pulse()['running'][0]['waitFor'], 'independent_review')
        report = project_story_board(self.repo)["activityReport"]
        self.assertEqual(report["stories"]["US-FOREST"]["status"], "waiting_review")
        self.assertEqual(report["active"]["activities"], 0)
        check = result['checkpointSha256']
        verdict = dict(checkpointSha256=check, reviewer=dict(session='peer', id='peer'),
                       outcomeAssessment=dict(status='gap', summary='Visual inspection found four gaps.'),
                       findings=[dict(id='F'+str(i), severity='material', status='open', description=gap)
                                 for i,gap in enumerate(('Unreadable outline','Jump on interrupt',
                                                         'First hit fatal','Contact across gap'))])
        self.send(a, 'verdict', dict(verdict, reviewer=dict(id='writer',session=a['session'])),
                  reject='independent|Reviewer|reviewer')
        failed = self.send(a, 'verdict', verdict)
        self.assertEqual(failed['stage'], 'correct_core')
        self.assertEqual(project_story_board(self.repo)["activityReport"]["stories"]["US-FOREST"]["status"],
                         "pending_rework")
        self.assertFalse(self.delivery('VIEW').get('coreExpansions'))
        proof = self.evidence('VIEW','final')
        done = dict(sourcePaths=['trees.py'], evidence=[proof])
        self.send(a, 'done', done, reject='independent')
        self.assertEqual(failed['regressions'], ['F0','F1','F2','F3'])
        red = self.probe(failed['regressions'], 'missing')
        (self.repo/'trees.py').write_text('corrected')
        repair = dict(core, response='Corrected all four cases.')
        self.send(a, 'core', repair, op='fixed', reject='regression')
        green = self.probe(failed['regressions'], 'visible')
        partial = self.probe(['F0','F1','F2'], 'visible')
        self.send(a, 'core', dict(repair, evidence=[red,partial]), op='fixed', reject='F3')
        self.send(a, 'core', dict(repair, evidence=[green]), op='fixed', reject='F0')
        corrected = self.send(a, 'core', dict(repair, evidence=[red,green]), op='fixed')
        passed = dict(verdict, findings=[], outcomeAssessment=dict(status='met', summary='Rechecked all four.'))
        self.send(a, 'verdict', passed, op='recheck', reject='stale')
        passed.update(checkpointSha256=corrected['checkpointSha256'])
        (self.repo/'trees.py').write_text('unreviewed')
        self.send(a, 'verdict', passed, op='recheck', reject='changed|match|stale')
        (self.repo/'trees.py').write_text('corrected')
        expanded = self.send(a, 'verdict', passed, op='recheck')
        self.assertEqual(expanded['stage'], 'expansion')
        from datetime import datetime, timedelta, timezone
        from aim_quality.progress import liveness
        delivery = self.delivery("VIEW")
        receipt = delivery["activityReceipts"][0]
        self.assertEqual(liveness(receipt, delivery=delivery)["status"], "unknown")
        later = datetime.now(timezone.utc) + timedelta(hours=1)
        self.assertEqual(liveness(receipt, later, delivery=delivery)["status"], "stale")
        self.send(a, 'done', done)
        d = self.delivery('VIEW')
        self.assertEqual(d['activityReceipts'][0]['status'], 'completed')
        self.assertEqual([v['eligible'] for v in d['coreReviews']], [False,True])
        self.assertEqual(len(d['coreExpansions']), 1)
        self.assertEqual(d['status'], 'in_progress')
        self.assertIn('EXPORT', [r['activityId'] for r in self.pulse()['ready']])

    def test_new_writer_still_needs_the_old_failure_and_the_same_expectation(self):
        self.prepare()
        a = self.target()
        self.send(a, 'start', dict(actionKey='build'))
        (self.repo/'trees.py').write_text('missing tree')
        core = dict(sourcePaths=['trees.py'], selfCheck=dict(method='Walk',observed='OK'))
        first = self.send(a, 'core', core)
        self.send(a, 'verdict', dict(
            checkpointSha256=first['checkpointSha256'], reviewer=dict(session='peer',id='peer'),
            findings=[dict(id='F1',severity='material',status='open',description='No tree after reopening'),
                      dict(id='F2',severity='advisory',status='open',description='Try a different color')],
            outcomeAssessment=dict(status='gap',summary='Missing after reopen')))
        self.send(a, 'stopped', dict(source='host',state='terminated',writerStopped=True,reason='Exited'))
        wave = self.pulse()
        self.assertEqual(next(w for w in wave['ready'] if w['activityId']=='FOREST')['regressions'], ['F1'])
        retry = dict(a, session='new', attempt=2)
        self.send(retry, 'start', dict(actionKey='correct'), op='retry')
        red = self.probe(['F1'], 'missing')
        (self.repo/'trees.py').write_text('persisted')
        self.send(retry, 'core', core, op='new-core', reject='F1')
        relaxed = self.run_cli('probe', body=dict(sourcePaths=['trees.py'],cases=[dict(
            id='F1',method='Open the saved view',expected='missing',observed='missing')]))['evidence']
        self.send(retry, 'core', dict(core,evidence=[red,relaxed]), op='new-core', reject='F1')
        green = self.probe(['F1'], 'visible')
        result = self.send(retry, 'core', dict(core,evidence=[red,green]), op='new-core')
        self.assertEqual(result['stage'], 'independent_core_review')

    def test_stage_is_one_revision_with_no_approval_and_auto_binds_pool_observation(self):
        key = 'FOREST'
        goal = self.goals[key]
        # Use the same quality plan as the established managed fixture.
        captured = {}
        def capture(cmd, body):
            captured[cmd] = body
            if cmd == 'plan':
                raise StopIteration
        self.call = capture
        with self.assertRaises(StopIteration):
            scheduler.ScheduleTests.plan(self, key)
        del self.call
        plan = captured['plan']
        graph = plan.pop('executionPlan')['orchestration']
        plan.pop('storyIds')
        pool = dict(version=1, choices=[dict(id='worker',model='sample-dev',reasoningEffort='high')],
                    budget=dict(maxStarts=2))
        graph['policy'].update(delegationAllowed=True)
        context = plan.pop('requestContext')
        payload = dict(delivery=plan, source=captured['request-record'], modelPool=pool,
                       outcomeCriteria=context['outcomeCriteria'],
                       boundaries=dict(stories=[dict(id='US-FOREST', outcomeId='INT-FOREST',
                                                     paths=['trees.py'], verification=[goal])],
                                       **{k:graph[k] for k in ('policy','coordinator','outcomes')}))
        raw = json.loads((self.repo/FILE).read_text())
        original = self.token
        self.run_cli('stage','--expected-sha256',original, body=dict(payload,outcomeCriteria={}),reject='outcome|coverage')
        staged = self.run_cli('stage','--expected-sha256',original,body=payload)
        d = self.delivery(key)
        self.assertEqual(staged['status'], 'planned')
        self.assertNotIn('approval',d)
        self.assertEqual(staged['scopeSha256'],d['scopeSha256'])
        self.assertEqual(json.loads((self.repo/FILE).read_text())['revision'],raw['revision']+1)
        self.run_cli('stage','--expected-sha256',original, body=payload,reject='Stale')
        self.call('approve', dict(deliveryId='DI-FOREST', authority=self.decision(key,'approve')))
        proof = [self.evidence(key,'activate')]
        self.call('orchestrate', dict(deliveryId='DI-FOREST',action='activate', coordinatorSession='coord-FOREST',
                  dispatchers=[dict(session='coord-FOREST',capability=self.capability,evidence=proof)],evidence=proof))
        target = dict(deliveryId='DI-FOREST',scopeSha256=d['scopeSha256'],coordinatorSession='coord-FOREST',
                      session='worker',activityId='implement',attempt=1)
        start = dict(actionKey='build',modelSelection=dict(choiceId='worker',task=goal,risk='Bounded view',
                                                          budgetReason='Preserve the review slot'))
        self.send(target,'start',dict(start,modelSelection=dict(start['modelSelection'],choiceId='other')),reject='pool')
        routing=self.repo/'route.json'
        spec=dict(deliveryId='DI-FOREST',scopeSha256=d['scopeSha256'],
                  activities=dict(implement=dict(scope='forest',work='bounded',risk='normal')),
                  available=[dict(model='sample-dev',reasoningEffort='high')])
        routing.write_text(json.dumps(spec))
        options=['--delivery-id','DI-FOREST','--slots','1','--session','coord-FOREST','--routing',str(routing)]
        wave=self.run_cli('pulse',*options)
        self.assertEqual(wave['ready'][0]['modelSelection']['choiceId'],'worker')
        routing.write_text(json.dumps(dict(spec,available=[])))
        self.assertFalse(self.run_cli('pulse',*options)['ready'])
        out = self.send(target,'start',dict(start,modelSelection=wave['ready'][0]['modelSelection']))
        self.assertEqual(out['launchSettings']['model'],'sample-dev')
        self.send(target,'observed',dict(source='host',dispatchAccepted=True,model='sample-dev',
                                         reasoningEffort='high',actualCost=None))
        usage = self.repo/'rates.json'
        from test_aim_usage import replay
        usage.write_text(json.dumps(replay()))
        wave = self.run_cli('pulse','--delivery-id','DI-FOREST','--slots','1','--usage',str(usage))
        self.assertIn('coordination_exceeds_development', wave['usage']['signals'])
        self.assertEqual(wave['deliveries'][0]['childAllowance']['remainingStarts'],1)
        self.assertEqual(wave['running'][0]['reportedModel'],'sample-dev')
        self.assertIsNone(self.delivery(key)['activityReceipts'][0]['modelObservation']['actualCost'])

        counters = replay()
        counters['samples'][0]['outputTokens'] += 100
        usage.write_text(json.dumps(counters))
        update = self.run_cli('pulse','--delivery-id','DI-FOREST','--slots','1','--usage',str(usage),
                              '--since',wave['cursor'])
        self.assertFalse(update['changed'], 'Routine usage growth should not wake the coordinator')
        observation = dict(source='host',dispatchAccepted=False,model='other',
                           reasoningEffort='high',actualCost=None)
        response = self.send(target,'observed', observation, op='mismatch')
        self.assertTrue(response['modelMismatch'])
        changed = self.run_cli('pulse','--delivery-id','DI-FOREST','--slots','1','--usage',str(usage),
                               '--since',wave['cursor'])
        self.assertEqual(changed['running'][0]['waitFor'],'resolve_model_mismatch')
        self.send(target,'observed',dict(observation, model='sample-dev',dispatchAccepted=True),op='later')
        (self.repo/'trees.py').write_text('unapproved author')
        self.send(target,'core',dict(sourcePaths=['trees.py'],selfCheck=dict(method='Look',observed='OK')),
                  reject='model')
        self.send(target,'stopped',dict(source='host',state='rejected',writerStopped=True,reason='Rejected'))
        self.assertEqual(self.delivery(key)['activityReceipts'][0]['status'],'failed')

    def test_changed_dependency_blocks_both_expansion_routes(self):
        self.prepare()
        scheduler.ScheduleTests.begin(self,'FOREST')
        scheduler.ScheduleTests.complete(self,'FOREST','trees.py')
        target = self.target('EXPORT')
        self.send(target,'start',dict(actionKey='export'))
        (self.repo/'export.py').write_text('original')
        core = self.send(target,'core',dict(sourcePaths=['export.py'],
                         selfCheck=dict(method='Open export',observed='Matches first tree')))
        verdict = dict(checkpointSha256=core['checkpointSha256'], reviewer=dict(session='peer',id='peer'),
                       findings=[],outcomeAssessment=dict(status='met',summary='Tree matched'))
        (self.repo/'trees.py').write_text('replacement')
        self.assertEqual(self.pulse()['running'][0]['waitFor'],'resolve_stale_inputs')
        self.send(target,'verdict',verdict,reject='stale')
        self.assertEqual(len(self.delivery('VIEW').get('coreExpansions',[])),1)
        (self.repo/'trees.py').write_text('product FOREST')
        checkpoint = dict(deliveryId='DI-VIEW',activityId='EXPORT',attempt=1,checkpointSha256=core['checkpointSha256'])
        report = self.call('core-review-record',dict(verdict, **checkpoint,
            implementers=[dict(id=k,session=k) for k in ('author-FOREST','dev-EXPORT')]))
        self.call('core-review',dict(checkpoint,report=report))
        (self.repo/'trees.py').write_text('new changed dependency')
        with self.assertRaisesRegex(ValueError,'stale'):
            self.call('expand-core',checkpoint)
        self.send(target,'stopped',dict(source='host',state='cancelled',writerStopped=True,reason='Stale dependency'))

    def test_blocked_delivery_keeps_claim_until_confirmed_stop_and_stays_blocked(self):
        self.prepare()
        a = self.target()
        self.send(a,'start',dict(actionKey='build'))
        self.call('block',dict(deliveryId='DI-VIEW',reason='Await fixture'))
        wave = self.pulse()
        self.assertFalse(wave['ready'])
        self.assertEqual(wave['running'][0]['waitFor'],'resolve_block')
        self.send(a,'stopped',dict(source='host',state='cancelled',writerStopped=True,reason='Stopped'))
        self.assertEqual(self.delivery('VIEW')['status'],'blocked')
        self.assertFalse(self.pulse()['running'])
        self.assertFalse(self.pulse()['ready'])
        self.call('unblock',dict(deliveryId='DI-VIEW',reason='Fixture available'))
        self.assertIn('FOREST',[row['activityId'] for row in self.pulse()['ready']])

    def test_bundled_receipt_journey_from_empty_project_to_owner_question(self):
        from importlib.util import module_from_spec, spec_from_file_location
        path = ROOT/'experiments/aim54-coordination/compare.py'
        spec = spec_from_file_location('aim_receipt_fixture',path)
        runner = module_from_spec(spec)
        spec.loader.exec_module(runner)
        clean = self.repo/'empty'
        clean.mkdir()
        result = runner.compare(clean, CLI.parent, True, exercise=True)
        self.assertEqual(result['verifiedCases'], 10)
        self.assertEqual(result['writerStarts'], 1)
        self.assertEqual(result['packageSizes'], [2]*5)
        self.assertEqual(result['failureInFirstPackage'], ['US-FARE / Save and reopen 1'])
        self.assertEqual(result['returned'], 4)
        self.assertFalse(result['reviewBeforeCorrection'])
        self.assertLess(result['resumeArgsBytes'], result['ledgerBytes'])
        self.assertEqual(result['status'], 'acceptance')
        d = json.loads((clean/FILE).read_text())['deliveries'][0]
        self.assertEqual(d['coreReviews'][0]['reviewerSession'],'peer')
        self.assertNotIn('acceptanceDecision', d)
        self.assertTrue(all(r['status']=='completed' for r in d['activityReceipts']))

    def test_handoff_reopens_only_the_selected_state_in_a_new_cli_process(self):
        self.prepare()
        wave = self.pulse()
        token = self.token
        receipt = self.run_cli('handoff','--delivery-id','DI-VIEW')
        self.assertEqual(token,self.token)
        args = receipt['resumeArgs']
        self.assertLess(len(json.dumps(args)),200)
        current = self.run_cli(args[0], *args[3:], '--slots','3')
        self.assertEqual(current['ready'],wave['ready'])
        self.assertEqual(current['brief']['coordinatorSession'],'coord')
        self.assertEqual(current['brief']['scopeSha256'], self.delivery('VIEW')['scopeSha256'])
        self.assertEqual(current['brief']['requestContext'], self.delivery('VIEW')['requestContext'])
        self.assertEqual(self.token,token)
        self.send(self.target(), 'start', dict(actionKey='build'))
        self.run_cli(args[0], *args[3:], '--slots','3', reject='Stale handoff')
        self.assertEqual(len(self.delivery('VIEW')['activityReceipts']),1)

    def test_before_planning_handoff_keeps_request_scoped_and_rejects_drift(self):
        source = dict(version=1, references=[], nonGoals=['no publication'],
            request=dict(kind='user',threadId='fixture',messageId='forest',text='A tree '+('x'*1000)),
            decisiveOutcomes=[dict(id='OUT-VIEW',text='Reopen the forest')])
        def launch(*args, body=None, status=0):
            result = subprocess.run([sys.executable,'-B',str(CLI),*args],cwd=self.repo, input=json.dumps(body),
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode,status,result.stderr)
            return json.loads(result.stderr if status else result.stdout)
        before = (self.repo/FILE).read_bytes()
        handoff = launch('handoff','--repo','.',body=source)
        args = handoff['resumeArgs']
        self.assertLess(len(json.dumps(args)),150)
        self.assertNotIn('tree',json.dumps(handoff))
        result = launch(*args)
        self.assertEqual(result['source'],source)
        self.assertFalse(result['authorityGranted'])
        (self.repo/result['sourceRequest']['path']).write_text('{}')
        launch(*args,status=2)
        self.assertEqual((self.repo/FILE).read_bytes(),before)
