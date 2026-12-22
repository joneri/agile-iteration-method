"""Two independently requested Native deliveries through the public Story CLI."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from aim_quality.orchestration import construct_default_graph
from aim_quality.orchestration_runtime import prepare_plan
from aim_stories import FILE, digest


class ParallelStories(unittest.TestCase):
    cli = ROOT / 'scripts/aim_stories.py'
    capability = dict(id='aim-native-orchestrator', version='4.9.0')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.token = None
        self.goals = {'FOREST': 'Paint pine trees along the road', 'DUEL': 'Equip the shield in combat'}
        self.paths = {'FOREST': 'trees.py', 'DUEL': 'shield.py'}
        for key, goal in self.goals.items():
            criteria = [dict(id='AC-1', text=goal)]
            self.call('import', dict(
                intents=[dict(id='INT-'+key, statement=goal)],
                epics=[dict(id='EPIC-'+key, intentId='INT-'+key, title=goal,
                            outcome=goal, acceptanceCriteria=criteria)],
                stories=[dict(id='US-'+key, epicId='EPIC-'+key, title=goal, persona='Player',
                              need=goal, benefit='Play the game', priority=1, status='ready',
                              acceptanceCriteria=criteria)]))

    def invoke(self, command, data, token, *options):
        args = [sys.executable, str(self.cli), '--repo', str(self.repo), command, *options]
        if token:
            args.extend(['--expected-sha256', token])
        return subprocess.run(args, input=json.dumps(data), capture_output=True, text=True, timeout=20)

    def call(self, command, data=None, *options, reject=None):
        result = self.invoke(command, data or {}, self.token, *options)
        if reject:
            self.assertNotEqual(result.returncode, 0)
            self.assertRegex(result.stderr, reject)
            self.assertEqual(self.token, hashlib.sha256((self.repo / FILE).read_bytes()).hexdigest())
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)
        self.token = out.get('storeSha256', self.token)
        return out

    def evidence(self, key, what, content=None):
        path = '.aim/' + key + '-' + what
        data = (content or (key + ' ' + what)).encode()
        (self.repo / path).write_bytes(data)
        return dict(path=path, sha256=hashlib.sha256(data).hexdigest())

    def delivery(self, key):
        state = json.loads((self.repo / FILE).read_bytes())
        return next(d for d in state['deliveries'] if d['id'] == 'DI-'+key)

    def plan(self, key, *, shared=None, budget=2, delegated=False):
        goal, story, intent = self.goals[key], 'US-'+key, 'INT-'+(shared or key)
        requirement = self.goals[shared or key]
        source = self.call('request-record', dict(version=1, references=[], nonGoals=[],
            request=dict(kind='user', threadId='fixture', messageId=key, text=goal),
            decisiveOutcomes=[dict(id='OUT-'+key, text=goal)]))
        graph = construct_default_graph('cohesive_delivery',
            [dict(id=intent, requirement=requirement, paths=[self.paths[key]])],
            dict(session='coord-'+key, capability=self.capability, permittedDecisions=['continue_bounded']),
            dict(delegationAllowed=False, maxWorkers=1, checkpointAttemptBudget=budget))
        check = dict(id='QC-PLAY', criteria=[story+'/AC-1'], kind='journey', stage='both',
                     workload=key, environment='fixture', method='Read the product', expected={'works':1}, goalIds=[])
        quality = dict(checks=[check], numericGoals='not_applicable', reviewPolicy=dict(mode='independent'),
            primaryResult=dict(checkId='QC-PLAY', notApplicableReason='No performance goal in this fixture.'),
            caseCoverage=dict(failureCases=dict(checkIds=['QC-PLAY']), resultValidity=dict(checkIds=['QC-PLAY']),
                nonDefaultModes=dict(notApplicableReason='One playable mode in this fixture.'),
                workloadFamilies=dict(notApplicableReason='Single functional check without metrics.')),
            rationale='Exercise the selected independent journey.',
            sharedRequirements=[dict(source=intent, requirement=requirement, checkIds=['QC-PLAY'])])
        owner = dict(kind='human')
        if delegated:
            owner = dict(kind='agent', id='owner', session='owner-'+key, decisions=['approve','accept'],
                         mandate=self.evidence(key, 'mandate', 'Delegate these fixture decisions for '+key))
        self.call('plan', dict(id='DI-'+key, title=goal, goal=goal, storyIds=[story],
            deliveryPolicy=dict(mode='ship', owner=owner),
            planEvidence=[self.evidence(key,'plan')], qualityPlan=quality,
            executionPlan=prepare_plan(graph, {story:[intent]}),
            requestContext=dict(sourceRequest=source, outcomeCriteria={'OUT-'+key:check['criteria']})))
        self.call('approve', dict(deliveryId='DI-'+key, authority=self.decision(key,'approve')))
        proof = [self.evidence(key,'activate')]
        self.call('orchestrate', dict(deliveryId='DI-'+key, action='activate', coordinatorSession='coord-'+key,
            dispatchers=[dict(session='coord-'+key, capability=self.capability, evidence=proof)], evidence=proof))

    def start(self, key):
        return dict(deliveryId='DI-'+key, activityId='implement', status='running',
                    coordinatorSession='coord-'+key, actionKey='build', session='author-'+key)

    def test_shared_intent_retains_history_but_renewal_cannot_be_borrowed(self):
        epic = self.call('status')['document']['epics'][1]
        self.call('refine', dict(epics=[dict(intentId='INT-FOREST', **{k:epic[k] for k in
            ['id','title','outcome','acceptanceCriteria']})]))
        self.plan('FOREST', budget=1)
        self.call('activity', self.start('FOREST'))
        self.call('activity', dict(deliveryId='DI-FOREST', activityId='implement', status='failed',
            session='author-FOREST', attempt=1, reason='Fixture stopped'))
        self.plan('DUEL', shared='FOREST', budget=1)
        self.call('activity', self.start('DUEL'), reject='request_owner_choice')
        campaign = self.call('status')['orchestration']['campaigns'][0]
        self.assertNotIn('ownerDecisionContext', campaign)
        self.assertEqual(campaign['deliveryIds'], ['DI-FOREST', 'DI-DUEL'])
        self.renew('FOREST', additionalAttempts=2)
        self.call('activity', dict(self.start('DUEL'), actionKey='retry-forest'), reject='different delivery')
        self.call('activity', dict(self.start('FOREST'), actionKey='retry-forest'))
        self.call('activity', dict(deliveryId='DI-FOREST', activityId='implement', status='failed',
            session='author-FOREST', attempt=2, reason='Fixture stopped again'))
        self.call('activity', self.start('DUEL'), reject='different delivery')
        state = self.call('status')['document']
        self.assertEqual([a['deliveryId'] for a in state['orchestration']['campaigns'][0]['attempts']],
                         ['DI-FOREST', 'DI-FOREST'])
        # Cancel only on an actual scoped owner decision in this fixture. Any
        # unspent allowance retires with the target. B can obtain its own.
        request = dict(deliveryId='DI-FOREST', reason='Owner retired forest work')
        preview = self.call('disposition-context', dict(request, operation='cancel'))
        proof = self.evidence('FOREST', 'cancel.json', json.dumps(preview['decisionEvidence']))
        self.call('cancel', dict(request, authority=dict(kind='user', scopeSha256=preview['scopeSha256'], **proof)))
        self.renew('DUEL', additionalAttempts=1)
        self.call('activity', dict(self.start('DUEL'), actionKey='retry-duel'))

    def renew(self, key, **extra):
        delivery = 'DI-'+key
        graph = self.call('graph', {}, '--delivery-id', delivery)
        decision = graph['orchestration']['campaigns'][0]['ownerDecisionContext']
        self.assertEqual(decision['scopeSha256'], self.delivery(key)['scopeSha256'])
        decision.update(decision='continue_bounded', actionKey='retry-'+key.lower(), **extra)
        proof = self.evidence(key,'extend.json',json.dumps(decision))
        self.call('orchestrate',dict(deliveryId=delivery, action='decide', evidence=[proof],
            reason='Fixture owner authorizes another diagnostic', authority=dict(kind='user',
            scopeSha256=decision['scopeSha256'], **proof), **{k:decision[k] for k in
            ['outcomeId','contextSha256','decision','actionKey','coordinatorSession']}, **extra))

    def test_same_product_via_an_alias_waits(self):
        source = self.repo / self.paths['FOREST']
        source.write_text('Shared file')
        alias = self.repo / 'Trees.py'
        if alias.exists():
            self.paths['DUEL'] = alias.name
        else:
            os.link(source, self.repo / self.paths['DUEL'])
        self.assertTrue(source.samefile(self.repo / self.paths['DUEL']))
        self.plan('FOREST')
        self.call('activity', self.start('FOREST'))
        self.plan('DUEL')
        self.call('dispatch-check', self.start('DUEL'), reject='DI-FOREST.*trees.py')
        self.call('activity', self.start('DUEL'), reject='DI-FOREST.*trees.py')

    def test_writer_cannot_enter_a_claimed_directory_through_a_link(self):
        (self.repo / 'world').mkdir()
        try:
            (self.repo / 'link').symlink_to('world', target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        self.paths.update(FOREST='world', DUEL='link/clouds.py')
        self.plan('FOREST')
        self.call('activity', self.start('FOREST'))
        self.plan('DUEL')
        self.call('activity', self.start('DUEL'), reject='link/clouds.py.*link')

    def test_only_overlapping_activity_waits(self):
        self.paths.update(FOREST='world', DUEL='world/game.py')
        self.plan('FOREST')
        self.plan('DUEL')
        duel = self.start('DUEL')
        self.assertTrue(self.call('dispatch-check', duel)['eligible'])
        self.call('activity', self.start('FOREST'))
        self.call('block', dict(deliveryId='DI-FOREST', reason='Waiting for art'))
        before = self.delivery('DUEL')
        graph = self.call('graph', {}, '--delivery-id', 'DI-DUEL')
        self.assertFalse(graph['recommendedIds'])
        context = self.call('continuation-context', dict(deliveryId='DI-DUEL'))
        self.assertIsNone(context['nextAction']['operation'])
        self.assertIn('DI-FOREST', context['nextAction']['reason'])
        for command in ['dispatch-check', 'activity']:
            self.call(command, duel, reject='DI-FOREST.*world')
        self.assertEqual(self.delivery('DUEL'), before)
        self.call('unblock', dict(deliveryId='DI-FOREST', reason='Art received'))
        self.call('activity', dict(deliveryId='DI-FOREST', activityId='implement',
            status='failed', session='author-FOREST', attempt=1, reason='Writer stopped without changes'))
        self.call('activity', duel)
        self.call('activity', self.start('FOREST'), reject='DI-DUEL.*world')

    def test_parallel_writers_and_independent_decisions(self):
        self.plan('FOREST')
        self.call('activity', self.start('FOREST'))
        self.plan('DUEL', delegated=True)
        self.call('activity', self.start('DUEL'))
        routed = subprocess.run([sys.executable, str(self.cli.with_name('aim_route.py')), '--repo', str(self.repo),
            '--text', 'Continue the shield separately from the forest'], capture_output=True, text=True, check=True, timeout=20)
        route = json.loads(routed.stdout)
        self.assertEqual(route['route'], 'native')
        self.assertIsNone(route['item'])
        overview = self.call('continuation-context')
        self.assertEqual(route['activeDeliveries'], overview['context']['activeDeliveries'])
        self.assertIsNone(overview['nextAction']['operation'])
        self.assertEqual([d['deliveryId'] for d in overview['context']['activeDeliveries']],
                         ['DI-FOREST', 'DI-DUEL'])
        self.assertEqual([g['deliveryId'] for g in self.call('graph')['executionGraphs']],
                         ['DI-FOREST', 'DI-DUEL'])
        for key in self.goals:
            self.assertEqual(self.delivery(key)['activityReceipts'][0]['status'], 'running')
        # Both workers operate on the same checkout. Neither can finish
        # before the other has written its product. Only ledger writes serialize.
        barrier = Barrier(2, timeout=15)
        def worker(key):
            path = self.repo / self.paths[key]
            with path.open('w') as stream:
                stream.write(self.goals[key])
                stream.flush()
                barrier.wait()
                self.assertTrue(all((self.repo / p).is_file() for p in self.paths.values()))
                barrier.wait()
            data = dict(deliveryId='DI-'+key, activityId='implement', attempt=1,
                        sourcePaths=[path.name], evidence=[self.evidence(key, 'checkpoint')])
            return key, data, self.invoke('core-checkpoint', data, self.token)
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = list(pool.map(worker, self.goals))
        self.assertEqual(sorted(r.returncode for _, _, r in attempts), [0, 1], attempts)
        self.token = self.call('status')['storeSha256']
        key, data, stale = next(x for x in attempts if x[2].returncode)
        self.assertIn('Stale product backlog digest', stale.stderr)
        self.assertEqual(self.delivery(key)['activityReceipts'][0]['session'], 'author-'+key)
        self.call('core-checkpoint', data)
        self.finish_pair()

    def advance(self, key, operation, **body):
        selection = dict(deliveryId='DI-'+key)
        c = self.call('continuation-context', selection, '--compact')
        self.assertEqual(c['nextAction']['operation'], operation, c['nextAction'])
        self.assertEqual(c['context']['deliveryId'], 'DI-'+key)
        request = dict(operationId=key+'-'+self.token[:16], contextSha256=c['contextSha256'],
                       selection=selection, input=body)
        return self.call('continue', request, '--receipt')

    def finish_writer(self, key):
        d = self.delivery(key)
        template = dict(deliveryId=d['id'], attempt=1, activityId='implement',
                        checkpointSha256=digest(d['coreCheckpoints'][-1]))
        actors = self.actors(key)
        core = self.call('core-review-record', dict(**template, **actors))
        self.advance(key, 'core-review', report=core)
        self.advance(key, 'expand-core')
        proof = self.evidence(key,'result')
        self.advance(key, 'activity', sourcePaths=[self.paths[key]], evidence=[proof])
        binding = self.delivery(key)['activityReceipts'][0]['sourceBindings']
        check = dict(checkId='QC-PLAY', workload=key, environment='fixture', method='Read the product',
                     observed={'works':int((self.repo / self.paths[key]).read_text()==self.goals[key])},
                     productBindingsSha256=digest(binding))
        report = dict(qualityMeasurementVersion='1.0', measurements=[], qualityCheckVersion='1.0', checks=[check])
        self.call('measure', dict(deliveryId=d['id'], bindings=binding,
                                  qualityMeasurements=[self.evidence(key,'measure.json',json.dumps(report))]))
        self.advance(key, 'activity', session='reviewer-'+key, actionKey='check')

    def actors(self, key):
        return dict(implementers=[dict(id='writer',session='author-'+key)],
                    reviewer=dict(id='reviewer',session='reviewer-'+key), findings=[],
                    outcomeAssessment=dict(status='met', summary='Fixture reviewer observed '+self.goals[key]))

    def review(self, key):
        body = dict(deliveryId='DI-'+key, activityId='integrate-review', attempt=1, finalized=True,
                    sourcePaths=[self.paths[key]], reviewMode='independent', **self.actors(key))
        proof = self.call('review-handoff', body)
        self.advance(key, 'activity', sourcePaths=body['sourcePaths'], evidence=[proof])
        self.advance(key, 'review', sourcePaths=body['sourcePaths'])
        return proof

    def ready(self, key, proof):
        self.advance(key, 'validate', evidence=[proof])
        validation = [self.evidence(key, 'validation')]
        self.advance(key, 'acceptance', evidence=validation,
                     criteria=[dict(storyId='US-'+key,criterionId='AC-1',evidence=validation)])

    def decision(self, key, operation='accept'):
        d = self.delivery(key)
        scope = d['acceptanceSha256' if operation == 'accept' else 'scopeSha256']
        owner = d['deliveryPolicy']['owner']
        if owner['kind'] == 'human':
            return dict(kind='user', scopeSha256=scope, **self.evidence(key, operation))
        payload = dict(ownerDecisionVersion=1, deliveryId=d['id'], operation=operation,
            id=owner['id'], session=owner['session'], scopeSha256=scope, decision='approved',
            reason='Fixture owner assessed this delivery independently.')
        return dict(kind='agent', scopeSha256=scope, id=owner['id'], session=owner['session'],
                    **self.evidence(key, operation+'.json', json.dumps(payload)))

    def finish_pair(self):
        self.call('review', dict(deliveryId='DI-DUEL', sourcePaths=['shield.py']), reject='unresolved')
        self.call('block', dict(deliveryId='DI-FOREST', reason='Waiting for art'))
        self.finish_writer('DUEL')
        self.call('unblock', dict(deliveryId='DI-FOREST', reason='Art received'))
        self.finish_writer('FOREST')
        proofs = {key:self.review(key) for key in reversed(self.goals)}
        self.call('validate',dict(deliveryId='DI-FOREST',evidence=[proofs['DUEL']]),reject='scope|review|handoff')
        for key in self.goals:
            self.ready(key, proofs[key])
        self.assertEqual({d['deliveryId'] for d in self.call('continuation-context')['context']['pendingOwnerDeliveries']},
                         {'DI-FOREST','DI-DUEL'})
        self.call('accept',dict(deliveryId='DI-DUEL',authority=self.decision('FOREST')),reject='scope|owner')
        repo, token = self.repo, self.token
        with tempfile.TemporaryDirectory() as copy:
            try:
                self.repo = shutil.copytree(repo, Path(copy)/'project')
                self.accept_pair(['FOREST','DUEL'])
            finally:
                self.repo, self.token = repo, token
        self.accept_pair(['DUEL','FOREST'], drift=True)

    def accept_pair(self, order, *, drift=False):
        first, second = order
        frozen = self.delivery(second)
        if drift:
            path = self.repo / self.paths[second]
            path.write_text('Unreviewed edit')
            self.call('status', reject='changed')
            for key in self.goals:
                handoff = subprocess.run([sys.executable, str(self.cli.with_name('aim_story_links.py')),
                    'owner-context', '--repo', str(self.repo), '--delivery-id', 'DI-'+key],
                    text=True, capture_output=True, check=True, timeout=20)
                self.assertEqual(json.loads(handoff.stdout)['ready'], key == first)
            graphs = self.call('graph')['executionGraphs']
            self.assertEqual([g['deliveryId'] for g in graphs if g.get('nativeEvidenceValid') is False],
                             [frozen['id']])
            self.call('accept', dict(deliveryId=frozen['id'], authority=self.decision(second)), reject='changed')
            self.call('import', dict(intents=[dict(id='INT-SKY', statement='Paint the sky')]))
            scoped = self.call('status', {}, '--delivery-id', 'DI-'+first, '--compact')
            self.assertEqual([d['id'] for d in scoped['document']['deliveries']], ['DI-'+first])
        self.advance(first, 'accept', authority=self.decision(first))
        self.assertEqual(self.delivery(second), frozen)
        if drift:
            done = self.call('status', {}, '--delivery-id', 'DI-'+first, '--compact')
            self.assertEqual(done['nextStep'], [])
            self.assertIsNone(done['progress']['recommendation']['nextAction']['operation'])
            self.assertEqual(done['document']['deliveries'][0]['status'], 'accepted')
            path.write_text(self.goals[second])
        self.advance(second, 'accept', authority=self.decision(second))
        state = self.call('status')['document']
        self.assertEqual([s['status'] for s in state['stories']], ['done','done'])
        for d in state['deliveries']:
            self.assertEqual(d['deliveryPolicy']['mode'], 'ship')
            self.assertEqual(d['acceptance']['scopeSha256'], d['acceptanceSha256'])
            self.assertEqual(len(d['activityReceipts']), 2)
        for campaign in state['orchestration']['campaigns']:
            target = campaign['outcomeId'].replace('INT-', 'DI-')
            self.assertEqual({r['deliveryId'] for r in campaign['attempts']}, {target})
