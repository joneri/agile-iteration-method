"""Exercise assignment sizing through the portable CLI without a product ledger."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / 'skills/agile-iteration-method/scripts/aim_orchestrate.py'


class Sizing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.spec = dict(model='gpt-6-luna', reasoningEffort='high', role='development',
                         task='Sokoban v1', controls='independent replay review v1',
                         resources='one writer, 15 min', unit='credits', asOf='test tariff v1', costBasis='estimated',
                         behaviorCases=['save', 'edit', 'replay', 'reload'],
                         together=[['edit', 'replay']], checkpointCounts=[1, 3],
                         integrationCheck='Edit the level while replay is open, then play it.')

    def run_cli(self, reject=False, **changes):
        result = subprocess.run([sys.executable, '-B', str(CLI), 'sizing'], input=json.dumps(dict(self.spec, **changes)),
                                cwd=self.repo, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2 if reject else 0, result.stderr or result.stdout)
        self.assertEqual(list(self.repo.iterdir()), [])
        data = json.loads(result.stderr if reject else result.stdout)
        self.assertFalse(data['authorityGranted'])
        if not reject:
            self.assertFalse(data['committed'])
        return data

    def test_integrated_failure_outweighs_cheaper_local_passes(self):
        plan = self.run_cli()
        self.assertEqual(plan['reason'], 'insufficient_evidence')
        self.assertIsNone(plan['suggestedCheckpoints'])
        self.assertEqual(plan['variants'][1]['steps'], [['save'], ['edit', 'replay'], ['reload']])
        self.assertEqual(plan['integrationCheck'], self.spec['integrationCheck'])
        rows = self.trials(plan)
        rows[-1]['outcome'] = 'critical'
        result = self.run_cli(trials=rows)
        self.assertEqual(result['suggestedCheckpoints'], 1)
        summary = result['variants'][1]
        self.assertEqual((summary['critical'], summary['passed']), (1, 2))
        self.assertEqual(summary['costPerSuccess'], '6')
        self.assertIn('coordination_exceeds_development', summary['signals'])

    def trials(self, plan):
        return [dict(profile=plan['profile'], block=str(b), id=f'{b}-{count}', checkpoints=count,
                     outcome='pass', rework=0, cost=dict(development=1, review=1,
                                                       coordination=2 if count == 3 else 8))
                for b in range(3) for count in (1, 3)]

    def test_matched_trials_only_and_no_automatic_transfer(self):
        plan = self.run_cli()
        rows = self.trials(plan)
        result = self.run_cli(trials=rows)
        self.assertEqual(result['suggestedCheckpoints'], 3)
        self.assertEqual(result['reason'], 'lower_cost')
        for key in ('model', 'reasoningEffort', 'role', 'task', 'controls', 'resources', 'unit', 'asOf', 'integrationCheck'):
            changed = self.run_cli(trials=rows, **{key:'different'})
            self.assertEqual(changed['excludedTrials'], 6)
            self.assertIsNone(changed['suggestedCheckpoints'])
        self.assertIsNone(self.run_cli(trials=rows, together=[])['suggestedCheckpoints'])
        self.assertIsNone(self.run_cli(trials=rows, costBasis='reported')['suggestedCheckpoints'])

    def test_missing_and_mixed_evidence(self):
        rows = self.trials(self.run_cli())
        for subset in (rows[:4], rows[:-1], rows[1:]):
            self.assertIsNone(self.run_cli(trials=subset)['suggestedCheckpoints'])
        for outcome in ('interrupted', 'unobserved'):
            self.assertIsNone(self.run_cli(trials=rows[:-1]+[dict(rows[-1], outcome=outcome)])['suggestedCheckpoints'])
        rows[-1]['cost']['review'] = None
        result = self.run_cli(trials=rows)
        self.assertIsNone(result['suggestedCheckpoints'])
        self.assertIsNone(result['variants'][1]['costPerSuccess'])
        rows[-1]['outcome'] = 'fail'
        rows[-2]['outcome'] = 'fail'
        self.assertIsNone(self.run_cli(trials=rows)['suggestedCheckpoints'])

    def test_avoid_a_cost_recommendation_with_conflicting_evidence(self):
        rows = self.trials(self.run_cli())
        rows[-1]['rework'] = 1
        self.assertIsNone(self.run_cli(trials=rows)['suggestedCheckpoints'])
        rows[-1]['rework'] = 0
        rows[-1]['cost']['coordination'] = 9
        self.assertIsNone(self.run_cli(trials=rows)['suggestedCheckpoints'])

    def test_exact_coverage_and_transitive_coupling(self):
        spec = dict(self.spec, behaviorAxes={'step': ['a','b','c','d']}, checkpointCounts=[1,2],
                    together=[['step=a','step=b'],['step=b','step=c']])
        del spec['behaviorCases']
        self.spec = spec
        self.assertEqual(self.run_cli()['variants'][1]['steps'], [['step=a','step=b','step=c'],['step=d']])
        self.run_cli(reject=True, checkpointCounts=[1,3])
        self.run_cli(reject=True, together=[['step=a','missing']])
        self.run_cli(reject=True, checkpointCounts=[True])
        self.run_cli(reject=True, checkpointCounts=[1,1])
        self.run_cli(reject=True, integrationCheck=' ')

    def test_reject_invalid_trials_and_duplicate_evidence(self):
        rows = self.trials(self.run_cli())
        for bad in (rows[0], dict(rows[0], id='second'), dict(rows[0], block='new'),
                    dict(rows[0], id='x', block='new', cost={'development':0}),
                    dict(rows[0], id='x', block='new', rework=True),
                    dict(rows[0], id='x', block='new', checkpoints=2),
                    dict(rows[0], id='x', block='new', outcome='self_pass')):
            self.run_cli(reject=True, trials=rows+[bad])

    def test_route_offers_advice_without_changing_story_or_worker_count(self):
        spec = self.repo / 'trial.json'
        spec.write_text(json.dumps(dict(self.spec, trials=self.trials(self.run_cli()))))
        boundaries = self.repo / 'plan.json'
        boundaries.write_text(json.dumps(dict(
            stories=[dict(id='US-GAME', outcomeId='INT-GAME', paths=['game'], verification=['replay'])],
            outcomes=[dict(id='INT-GAME', requirement='Play the current level.', paths=['game'])],
            coordinator=dict(session='lead', capability=dict(id='aim-native-orchestrator', version='4.9.0'),
                             permittedDecisions=['continue_bounded']),
            policy=dict(maxWorkers=4, delegationAllowed=True, checkpointAttemptBudget=8,
                        parallelBenefit='Independent tests before integration.'))))

        def route(*extra):
            command = [sys.executable, '-B', str(CLI.with_name('aim_route.py')), '--repo', str(self.repo),
                       '--managed', '--plan-input', str(boundaries), *extra]
            return json.loads(subprocess.check_output(command, text=True))

        before = route()
        after = route('--sizing-input', str(spec))
        self.assertEqual(after.pop('sizingAdvice')['suggestedCheckpoints'], 3)
        self.assertEqual(after, before)
        self.assertFalse((self.repo / '.aim').exists())

    def test_eighty_checks_need_no_new_stories(self):
        labels = [str(i) for i in range(80)]
        result = self.run_cli(behaviorCases=labels, together=[], checkpointCounts=[4,16,40,80])
        for variant in result['variants']:
            self.assertEqual(len(variant['steps']), variant['checkpoints'])
            self.assertEqual(sum(variant['steps'], []), labels)
        self.assertTrue(result['sameWriter'])

    def test_costs_from_usage_and_quality_only_advice(self):
        rows = self.trials(self.run_cli())
        samples = [dict(role=r, session=r, turn='1', model='test', inputTokens=10,
                        cachedInputTokens=0, outputTokens=0) for r in ('coordination','development','review')]
        rates = dict(unit=self.spec['unit'], asOf=self.spec['asOf'], rates={'test':[1,1,1]}, samples=samples)
        usage = json.loads(subprocess.check_output([sys.executable, '-B', str(CLI), 'usage'],
                                                   text=True, input=json.dumps(rates)))
        for row in rows[1::2]:
            row['cost'] = {k: v['estimated'] for k,v in usage['roles'].items()}
        result = self.run_cli(trials=rows)
        self.assertEqual(result['variants'][1]['totalCost'], '0.00009')
        self.assertEqual(result['suggestedCheckpoints'], 3)
        rows[-1]['cost']['review'] = 'NaN'
        self.run_cli(reject=True, trials=rows)
        rows[-1]['cost'] = None
        rows[0]['outcome'] = 'critical'
        self.assertEqual(self.run_cli(trials=rows)['reason'], 'only_consistent_pass')

    def test_luna_gets_local_packages_then_exact_trials_can_restore_one(self):
        source = self.repo/'sizing.json'
        def route(spec, *args):
            source.write_text(json.dumps(spec))
            output = subprocess.check_output([sys.executable,'-B',str(CLI.with_name('aim_route.py')),
                '--repo',str(self.repo),'--sizing-input',str(source),*args],text=True)
            return json.loads(output)
        rows = self.trials(self.run_cli())
        first = route(self.spec)
        self.assertEqual(first['route'],'direct')
        self.assertIsNone(first['sizingAdvice']['suggestedCheckpoints'])
        work = first['workPackages']
        self.assertEqual(work['steps'],[['save'],['edit','replay'],['reload']])
        self.assertEqual(work['basis'],'provisional_model_default')
        self.assertTrue(work['sameWriter'])
        self.assertNotIn('workPackages',route(self.spec,'--model','unknown'))
        for row in rows:
            if row['checkpoints']==3:
                row['outcome']='critical'
        learned = dict(self.spec,trials=rows)
        result = route(learned)['workPackages']
        self.assertEqual(result['basis'],'paired_trials')
        self.assertEqual(result['steps'],[self.spec['behaviorCases']])
        self.assertEqual(route(learned,'--model','gpt-6-luna','--reasoning-effort','low')['workPackages']['basis'],
                         'provisional_model_default')
        self.assertFalse((self.repo/'.aim').exists())

    def test_direct_checklist_does_not_need_a_story_or_a_trial(self):
        spec = dict(model='gpt-6-luna',behaviorCases=['a','b','c'],together=[['a','b']])
        result = json.loads(subprocess.check_output([sys.executable,'-B',str(CLI),'coverage','--repo',str(self.repo)],
                                                  text=True,input=json.dumps(spec)))
        self.assertEqual(result['workPackages']['steps'],[['a','b'],['c']])
        self.assertFalse(result['verified'])
        self.assertFalse((self.repo/'.aim').exists())

    def test_native_freezes_matched_advice_and_honors_the_selected_effort(self):
        from aim_quality.sizing import assignment_packages
        trials = self.trials(self.run_cli())
        for row in trials:
            if row['checkpoints']==3:
                row['outcome']='fail'
        spec = dict(self.spec,trials=trials)
        story = dict(id='US-ORDER',outcomeId='INT-ORDER',paths=['receipt.py'],
                     behaviorCases=spec['behaviorCases'],together=spec['together'],sizing=spec)
        boundaries = dict(stories=[story],outcomes=[dict(id='INT-ORDER',requirement='Reopen',paths=['receipt.py'])],
                         coordinator=dict(session='lead',capability=dict(id='aim-native-orchestrator',version='4.9.0'),
                                          permittedDecisions=['continue_bounded']),
                         policy=dict(maxWorkers=1,delegationAllowed=True,checkpointAttemptBudget=3))
        cmd = [sys.executable,'-B',str(CLI),'plan']
        plan = json.loads(subprocess.check_output(cmd,text=True,input=json.dumps(boundaries)))
        self.assertNotIn('trials',plan['orchestration']['nodes'][0]['sizing'])
        pair = dict(model='gpt-6-luna',reasoningEffort='high')
        receipt = dict(activityId='implement',modelSelection=dict(requested=pair))
        def work():
            return assignment_packages(dict(executionPlan=plan),receipt)
        self.assertEqual(len(work()['steps']),1)
        self.assertEqual(work()['basis'],'paired_trials')
        pair['reasoningEffort']='xhigh'
        self.assertEqual(list(map(len,work()['steps'])),[1,2,1])
        pair['model']='unrelated-luna'
        self.assertIsNone(work())
        pair['model']='gpt-6-luna'
        receipt['modelObservation']=dict(dispatchAccepted=True,model='unknown',reasoningEffort='xhigh')
        self.assertIsNone(work())
        story['behaviorCases']=['unrelated']
        story['together']=[]
        rejected = subprocess.run(cmd,text=True,input=json.dumps(boundaries),capture_output=True)
        self.assertEqual(rejected.returncode,2)
        self.assertIn('ordered writer cases',rejected.stderr)
