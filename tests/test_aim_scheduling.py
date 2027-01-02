"""Exercise next-work selection against real approved Native activity receipts."""
from pathlib import Path
import json
import subprocess
import sys
import unittest

import test_aim_parallel_stories as parallel
import test_aim_model_pool as pooled
from aim_quality.orchestration import construct_default_graph
from aim_quality.orchestration_runtime import prepare_plan
from aim_stories import digest, execute, FILE, StoryError

ROOT = Path(__file__).resolve().parents[1]


class ScheduleTests(unittest.TestCase):
    capability = parallel.ParallelStories.capability
    setUp = parallel.ParallelStories.setUp
    evidence = parallel.ParallelStories.evidence
    delivery = parallel.ParallelStories.delivery
    decision = parallel.ParallelStories.decision
    plan = parallel.ParallelStories.plan
    start = parallel.ParallelStories.start

    def call(self, command, request):
        if command in {'request-record', 'core-review-record'}:
            data = parallel.ParallelStories.invoke(self, command, request, self.token)
            self.assertEqual(data.returncode, 0, data.stderr)
            return json.loads(data.stdout)
        result = execute(self.repo, command, request, self.token)
        self.token = result['storeSha256']
        return result

    cli = ROOT / 'scripts/aim_stories.py'

    def wave(self, slots=4, ids=None):
        from aim_quality.scheduling import schedule
        result = schedule(self.repo, slots=slots, delivery_ids=ids)
        self.assertEqual(result['storeSha256'], self.token)
        self.assertFalse(result['authorityGranted'])
        return result

    def orchestrate(self, operation, *args, body=None):
        command = [sys.executable, str(ROOT/'scripts/aim_orchestrate.py'), operation,
                   '--repo', str(self.repo), *args]
        result = subprocess.run(command, input=json.dumps(body), capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def prepare(self, *, budget=6, duplicate=False, approve=True, automatic=False, axes=None, host_policy=None):
        goal, criteria = self.goals['FOREST'], [dict(id='AC-1', text='Check the current view')]
        names = ['FOREST', 'MAP', 'LIGHT', 'EXPORT']
        stories = ['US-'+name for name in names]
        self.call('import', dict(stories=[
            dict(id=sid, epicId='EPIC-FOREST', title=sid, persona='Player', need='View '+sid,
                 benefit='Navigation', priority=1, status='ready', acceptanceCriteria=criteria)
            for sid in stories[1:]]))
        source = self.call('request-record', dict(version=1, references=[], nonGoals=[],
            request=dict(kind='user', threadId='fixture', messageId='forest', text=goal),
            decisiveOutcomes=[dict(id='OUT-VIEW', text=goal)]))
        paths = ['trees.py', 'map.py', 'light.py', 'export.py']
        graph = construct_default_graph('cohesive_delivery',
            [dict(id='INT-FOREST', requirement=goal, paths=paths)],
            dict(session='coord', capability=self.capability, permittedDecisions=['continue_bounded']),
            dict(delegationAllowed=True, maxWorkers=3, checkpointAttemptBudget=budget,
                 parallelBenefit='Three disjoint components can be built before export.'))
        if automatic:
            proposals = [dict(id=s, outcomeId='INT-FOREST', paths=[p], verification=['View '+s])
                         for s,p in zip(stories, paths)]
            proposals[-1]['reads'] = ['trees.py']
            if axes is not None:
                proposals[0]['behaviorAxes'] = axes
            plan = self.orchestrate('plan', body=dict(stories=proposals, **{
                k: graph[k] for k in ('outcomes', 'coordinator', 'policy')}))
        else:
            # Preserve custom graphs including explicitly supplied competing claims.
            writer, review = graph['nodes']
            graph['origin'] = dict(kind='custom', reference='view-fixture')
            graph['nodes'] = [dict(writer, id=k, paths=[p], dependsOn=['FOREST'] if k=='EXPORT' else [])
                              for k,p in zip(names, paths)]
            if duplicate:
                graph['nodes'].append(dict(writer, id='DUP', paths=['trees-other.py']))
                graph['outcomes'][0]['paths'].append('trees-other.py')
            graph['nodes'].append(dict(review, dependsOn=[a['id'] for a in graph['nodes']]))
            plan = prepare_plan(graph, {sid:['INT-FOREST'] for sid in stories})
            for a in plan['activities'][:-1]:
                a['storyIds'] = ['US-FOREST' if a['id']=='DUP' else 'US-'+a['id']]
        check = dict(id='QC-VIEW', criteria=[s+'/AC-1' for s in stories], kind='journey', stage='both',
                     workload='map', environment='fixture', method='Read the view', expected={'works':1}, goalIds=[])
        quality = dict(checks=[check], numericGoals='not_applicable', reviewPolicy=dict(mode='independent'),
            primaryResult=dict(checkId='QC-VIEW', notApplicableReason='No performance goal.'),
            caseCoverage=dict(failureCases=dict(checkIds=['QC-VIEW']), resultValidity=dict(checkIds=['QC-VIEW']),
                nonDefaultModes=dict(notApplicableReason='One mode.'),
                workloadFamilies=dict(notApplicableReason='Functional check.')),
            rationale='Exercise all views.', sharedRequirements=[
                dict(source='INT-FOREST', requirement=goal, checkIds=['QC-VIEW'])])
        self.call('plan', dict(id='DI-VIEW', title=goal, goal=goal, storyIds=stories,
            planEvidence=[self.evidence('VIEW','plan')], qualityPlan=quality, executionPlan=plan,
            requestContext=dict(sourceRequest=source, outcomeCriteria={'OUT-VIEW':check['criteria']})))
        if approve:
            self.call('approve', dict(deliveryId='DI-VIEW', authority=self.decision('VIEW','approve')))
            proof = [self.evidence('VIEW','activate')]
            self.call('orchestrate', dict(deliveryId='DI-VIEW', action='activate', coordinatorSession='coord',
                dispatchers=[dict(session='coord', capability=self.capability, evidence=proof)], evidence=proof,
                **({'hostExecution':host_policy} if host_policy else {})))

    def begin(self, key):
        return self.call('activity', dict(deliveryId='DI-VIEW', activityId=key, status='running',
            coordinatorSession='coord', actionKey='build-'+key, session='author-'+key))

    def complete(self, key, path):
        (self.repo / path).write_text('product '+key)
        attempt = sum(r['activityId']==key for r in self.delivery('VIEW')['activityReceipts'])
        target = dict(deliveryId='DI-VIEW', activityId=key, attempt=attempt)
        sources = dict(sourcePaths=[path], evidence=[self.evidence(key, 'outcome')])
        self.call('core-checkpoint', dict(**target, **sources))
        delivery = self.delivery('VIEW')
        checkpoint = dict(**target, checkpointSha256=digest(delivery['coreCheckpoints'][-1]))
        proof = self.call('core-review-record', dict(**checkpoint,
            implementers=[dict(id=s, session=s) for s in sorted({r['session'] for r in delivery['activityReceipts']})],
            reviewer=dict(id='fixture-review', session='reviewer'), findings=[],
            outcomeAssessment=dict(status='met', summary='Synthetic reviewer checked the requested view.')))
        self.call('core-review', dict(**checkpoint, report=proof))
        self.call('expand-core', checkpoint)
        self.call('activity', dict(**target, **sources, session='author-'+key, status='completed'))

    def test_same_delivery_three_writers_unlock_only_one_dependency_then_review(self):
        self.prepare(automatic=True)
        before = (self.repo / FILE).read_bytes()
        self.assertEqual(self.wave(0)['ready'], [])
        self.assertEqual(len(self.wave(1)['ready']), 1)
        first = self.orchestrate('schedule', '--slots', '3', '--delivery-id', 'DI-VIEW')
        self.assertEqual((self.repo / FILE).read_bytes(), before)
        self.assertEqual([r['activityId'] for r in first['ready']], ['work-1','work-2','work-3'])
        for row in first['ready']:
            self.begin(row['activityId'])
        self.assertEqual(len(self.wave()['running']), 3)
        self.assertEqual(self.wave()['ready'], [])
        selection = dict(deliveryId='DI-VIEW', activityId='work-2')
        result = parallel.ParallelStories.invoke(self, 'continuation-context', selection, self.token, '--compact')
        self.assertEqual(result.returncode, 0, result.stderr)
        step = json.loads(result.stdout)['nextAction']
        self.assertEqual(step['operation'], 'core-checkpoint')
        self.assertEqual(step['requestTemplate'], dict(**selection, attempt=1))
        self.complete('work-1', 'trees.py')
        self.assertEqual([r['activityId'] for r in self.wave()['ready']], ['work-4'])
        self.begin('work-4')
        for key,path in (('work-2', 'map.py'),('work-3', 'light.py'),('work-4', 'export.py')):
            self.complete(key, path)
        self.assertEqual([r['kind'] for r in self.wave()['ready']], ['review'])
        from aim_stories import dispatch_check
        review = self.wave()['ready'][0]
        proof = [self.evidence('VIEW','enable')]
        self.call('orchestrate', dict(deliveryId='DI-VIEW', action='activate', coordinatorSession='coord',
            previousCoordinatorSession='coord', hostExecution=dict(turns=10, reserve=2),
            dispatchers=[dict(session='coord', capability=self.capability, evidence=proof)], evidence=proof))
        request = dict(deliveryId='DI-VIEW', activityId=review['activityId'], status='running',
                       actionKey=review['actionKey'], coordinatorSession='coord', session='author-work-1',
                       host=dict(available=['local'], resources={'local':[]}))
        with self.assertRaisesRegex(ValueError, 'implementation session'):
            dispatch_check(self.repo, request, self.token)
        request['session'] = 'fresh-reviewer'
        from unittest.mock import patch
        with patch('aim_quality.host_execution.codex_turn',return_value=None):
            self.assertEqual(dispatch_check(self.repo, request, self.token)['execution']['mode'], 'local')

    def mixed_queue(self, *, linked_read=False):
        from aim_quality.task_queue import execute
        from aim_quality.task_simulation import fixture

        self.prepare()
        self.call('move', dict(storyIds=['US-DUEL'],column='in_progress'))
        spec = fixture(4)
        spec['storyId'] = spec['id'] = 'US-DUEL'
        if linked_read:
            spec['tree']['children'][0]['reads'] = ['linked.py']
        else:
            spec['tree']['children'][0]['writes'] = ['trees.py']
            spec['tree']['children'][2]['reads'] = ['trees.py']

        def queue(action, **fields):
            return execute(self.repo,dict(id='US-DUEL',action=action,**fields))

        queue('create',plan=spec)
        return queue

    def test_native_write_cannot_be_read_via_hardlinked_queue_input(self):
        import os

        queue = self.mixed_queue(linked_read=True)
        (self.repo / 'trees.py').write_text('initial')
        os.link(self.repo / 'trees.py', self.repo / 'linked.py')
        self.begin('FOREST')
        wave = queue('claim', slots=2)
        self.assertEqual([j['id'] for j in wave['assignments']], ['t2'])
        self.assertNotEqual(wave['states']['t1'], 'ready')

    def test_native_running_writer_holds_only_overlapping_queue_assignment(self):
        queue = self.mixed_queue()
        self.begin('FOREST')
        wave = queue('claim',slots=2)
        self.assertEqual([j['id'] for j in wave['assignments']], ['t2'])
        self.assertEqual(wave['states']['t1'],'occupied')
        # An unrelated queue writer's checked bytes must not be attributed to FOREST.
        job = wave['assignments'][0]
        (self.repo/'out-2.txt').write_text('other')
        queue('submit',ticket=job['ticket'],session='queue-dev',choice=job['choice'],cost=1)
        self.complete('FOREST','trees.py')
        self.assertEqual(queue('status')['states']['t1'],'occupied')

    def test_queue_holds_native_dispatch_until_stop(self):
        from aim_stories import dispatch_check
        queue = self.mixed_queue()
        job = queue('claim',slots=1)['assignments'][0]
        start = dict(deliveryId='DI-VIEW',activityId='FOREST',session='dev',
                     coordinatorSession='coord',status='running',actionKey='build')
        with self.assertRaisesRegex(ValueError,'trees.py'):
            dispatch_check(self.repo,start,self.token)
        with self.assertRaisesRegex(ValueError,'trees.py'):
            self.call('activity',start)
        self.begin('MAP')
        queue('stop',ticket=job['ticket'],session='queue-dev',cost=1,reason='confirmed stop')
        self.begin('FOREST')

    def test_legacy_delivery_cannot_reuse_a_reserved_host_session(self):
        from unittest.mock import patch
        from aim_stories import dispatch_check
        self.prepare(host_policy=dict(turns=8,reserve=2))
        self.plan('DUEL')
        host=dict(available=['local'],resources={'local':[]},selected=['local','shared'])
        with patch('aim_quality.host_execution.codex_turn',return_value=None):
            self.call('activity',dict(deliveryId='DI-VIEW',activityId='FOREST',session='author-DUEL',
                      coordinatorSession='coord',status='running',actionKey='build',host=host))
        with self.assertRaisesRegex(ValueError,'occupied'):
            dispatch_check(self.repo,self.start('DUEL'),self.token)
        with self.assertRaisesRegex(ValueError,'occupied'):
            self.call('activity',self.start('DUEL'))

    def test_host_preview_never_uses_a_real_session_identity(self):
        self.prepare()
        self.call('activity', dict(deliveryId='DI-VIEW', activityId='FOREST', status='running',
                  coordinatorSession='coord', actionKey='build-forest', session='preview-0'))
        proof = [self.evidence('VIEW','enable')]
        self.call('orchestrate', dict(deliveryId='DI-VIEW', action='activate', coordinatorSession='coord',
            previousCoordinatorSession='coord', hostExecution=dict(turns=10, reserve=2),
            dispatchers=[dict(session='coord', capability=self.capability, evidence=proof)], evidence=proof))
        host = {key:dict(available=['local'],resources={'local':[]}) for key in ('MAP','LIGHT')}
        wave = self.orchestrate('schedule', '--slots', '2', '--delivery-id', 'DI-VIEW',
                                '--session', 'coord', '--host', json.dumps(host))
        self.assertEqual([r['activityId'] for r in wave['ready']], ['MAP', 'LIGHT'])

    def test_no_silent_replacement_of_stale_native_writer(self):
        self.prepare()
        self.begin('FOREST')
        self.complete('FOREST','trees.py')
        self.begin('EXPORT')
        (self.repo/'trees.py').write_text('changed')
        self.begin('FOREST')
        self.complete('FOREST','trees.py')
        wave = self.wave()
        self.assertEqual(wave['running'][0]['status'], 'stale')
        self.assertNotIn('EXPORT', [r['activityId'] for r in wave['ready']])
        with self.assertRaisesRegex(StoryError, 'running'):
            self.begin('EXPORT')
        self.call('activity', dict(deliveryId='DI-VIEW', activityId='EXPORT', status='failed',
                                  session='author-EXPORT', attempt=1, reason='Stopped after changed inputs'))
        self.begin('EXPORT')

    def test_one_native_writer_per_story_even_under_different_paths(self):
        self.prepare(duplicate=True)
        self.begin('FOREST')
        with self.assertRaisesRegex(StoryError, 'US-FOREST'):
            self.begin('DUP')

    def test_preview_shares_the_actual_campaign_allowance(self):
        self.prepare(budget=2)
        wave = self.wave()
        self.assertEqual(len(wave['ready']), 2)
        self.assertIn('request_owner_choice', str(wave['waiting']))
        self.assertNotIn('activityReceipts', self.delivery('VIEW'))

    def test_plan_approval_and_host_slots(self):
        self.prepare(approve=False)
        self.assertEqual(self.wave()['ready'], [])
        for count in (-1,False,None,1.5):
            with self.assertRaises(ValueError):
                self.wave(count)
        with self.assertRaises(ValueError):
            self.wave(ids=['DI-MISSING'])

    def test_cross_delivery_path_conflict_and_independent_capacity(self):
        self.paths['DUEL'] = self.paths['FOREST']
        self.plan('DUEL')
        self.prepare()
        self.call('activity', self.start('DUEL'))
        wave = self.wave(ids=['DI-VIEW'])
        self.assertEqual([r['activityId'] for r in wave['ready']], ['MAP','LIGHT'])
        self.assertIn('DI-DUEL', str(wave['waiting']))
        self.assertEqual(len(self.wave(1)['ready']),1)

    def test_cross_delivery_claims_simulated_before_dispatch(self):
        self.paths['DUEL'] = self.paths['FOREST']
        self.plan('FOREST')
        self.plan('DUEL')
        self.assertEqual(len(self.wave()['ready']),1)
        self.assertIn('holds', str(self.wave()['waiting']))


class CostScheduleTests(unittest.TestCase):
    setUp = pooled.ModelPoolTests.setUp
    artifact = pooled.ModelPoolTests.artifact
    mutate = pooled.ModelPoolTests.mutate
    authority = pooled.ModelPoolTests.authority
    activate = pooled.ModelPoolTests.activate
    plan_pool = pooled.ModelPoolTests.plan_pool
    start_request = pooled.ModelPoolTests.start_request

    def choices(self, amounts):
        return [dict(deliveryId='DI-1', activityId='read-'+str(i),
                     modelSelection=self.start_request(index=i, estimate=amount)['modelSelection'])
                for i, amount in enumerate(amounts, start=1)]

    def test_pool_no_free_unknown_estimate_and_smaller_independent_choice(self):
        from aim_quality.scheduling import schedule
        self.plan_pool(cost_limit=1.0)
        self.assertFalse(schedule(self.repo, slots=3)['ready'])
        partial = schedule(self.repo, slots=3, selections=self.choices([.6,.5,.4]))
        self.assertEqual([r['activityId'] for r in partial['ready']], ['read-1', 'read-3'])
        self.assertIn('cost allowance', str(partial['waiting']))
        self.mutate('activity', self.start_request(estimate=.6))
        wave = schedule(self.repo, slots=3, selections=self.choices([.6,None,.4]))
        self.assertIn('unknown cost is not free', str(wave['waiting']))
        self.assertEqual([r['activityId'] for r in wave['ready']], ['read-3'])

    def test_pool_starts_are_shared_across_candidates(self):
        from aim_quality.scheduling import schedule
        self.plan_pool(max_starts=1)
        result = schedule(self.repo, slots=3, selections=self.choices([None,None,None]))
        self.assertEqual(len(result['ready']),1)
        self.assertIn('start allowance',str(result['waiting']))
