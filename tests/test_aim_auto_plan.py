"""The caller supplies verified Story scopes, not an author graph."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AutoPlan(unittest.TestCase):
    def setUp(self):
        self.stories = [dict(id='US-'+p, outcomeId='INT-BILL', paths=[p]) for p in ('price', 'tax', 'days', 'bill')]
        self.stories[-1]['reads'] = ['price/rule', 'tax']
        self.stories[-1]['dependsOn'] = ['US-days']
        self.policy = dict(maxWorkers=4, delegationAllowed=True, checkpointAttemptBudget=8,
                           parallelBenefit='Independent rule tests before joining the order.')
        self.data = dict(stories=self.stories,
            outcomes=[dict(id='INT-BILL', requirement='Issue correct bills.', paths=['price','tax','days','bill'])],
            coordinator=dict(session='coord', capability=dict(id='aim-native-orchestrator',version='4.9.0'),
                             permittedDecisions=['continue_bounded']), policy=self.policy)

    def plan(self, reject=False):
        result = subprocess.run([sys.executable, str(ROOT/'scripts/aim_orchestrate.py'), 'plan'],
            input=json.dumps(self.data), capture_output=True, text=True)
        if reject:
            self.assertNotEqual(result.returncode, 0)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)['activities']

    def test_infer_dependencies_within_one_request(self):
        tasks = self.plan()
        self.assertEqual([a['storyIds'] for a in tasks[:-1]], [[s['id']] for s in self.stories])
        self.assertEqual([a['dependsOn'] for a in tasks[:3]], [[],[],[]])
        self.assertEqual(set(tasks[3]['dependsOn']), {a['id'] for a in tasks[:3]})
        self.assertEqual(set(tasks[-1]['dependsOn']), {a['id'] for a in tasks[:-1]})

    def test_coupled_writes_get_one_owner_other_work_can_still_run(self):
        self.stories[1]['paths'].append('price/rounding')
        tasks = self.plan()
        self.assertEqual(tasks[0]['storyIds'], ['US-price','US-tax'])
        self.assertEqual(tasks[1]['dependsOn'], [])
        self.assertEqual(len(tasks),4)

    def test_shared_external_resource_and_dependency_order(self):
        for story in self.stories[:2]:
            story['resources'] = ['one-test-database']
        self.stories[0]['dependsOn']=['US-tax']
        work = self.plan()
        self.assertEqual(work[0]['dependsOn'],[work[1]['id']])
        self.assertFalse(work[2]['dependsOn'])

    def test_no_delegation_no_budget_no_split(self):
        self.policy['delegationAllowed'] = False
        self.assertEqual(len(self.plan()),2)
        self.policy.update(delegationAllowed=True,checkpointAttemptBudget=1)
        self.assertEqual(len(self.plan()),2)

    def test_unknown_or_cyclic_dependency_rejected(self):
        self.stories[-1]['dependsOn'].append('US-price')
        for dep in ('US-bill','US-unknown'):
            self.stories[0]['dependsOn'] = [dep]
            self.plan(reject=True)


    def test_implied_cycle_coalesces_without_losing_independent_work(self):
        self.stories[-1].update(paths=['price/rounding'], reads=['tax'], dependsOn=[])
        self.stories[1]['reads'] = ['price']
        groups = [set(t['storyIds']) for t in self.plan()[:-1]]
        self.assertIn({'US-price', 'US-tax', 'US-bill'}, groups)
        self.assertIn({'US-days'}, groups)

    def test_real_portable_entry_recommends_split_only_when_justified(self):
        with tempfile.TemporaryDirectory() as folder:
            cli = ROOT / 'skills/agile-iteration-method/scripts/aim_route.py'
            file = Path(folder) / 'analysis.json'
            for delegated,expected in ((True,'native'),(False,'direct')):
                self.policy['delegationAllowed'] = delegated
                file.write_text(json.dumps(self.data))
                result = json.loads(subprocess.check_output(
                    [sys.executable, str(cli), '--repo', folder, '--plan-input', str(file)]))
                self.assertEqual(result['route'],expected)
                self.assertEqual('executionPlan' in result,delegated)
                self.assertFalse((Path(folder)/'.aim').exists())
