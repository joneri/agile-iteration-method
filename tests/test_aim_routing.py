"""Validate the model choices a host actually receives from the portable CLI."""
from datetime import date, timedelta
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/agile-iteration-method/scripts'
MODELS = ('gpt-6-luna','gpt-6.1-terra','gpt-6.2-sol','gpt-6.3-astra')
PAIRS = [dict(model=m,reasoningEffort='xhigh') for m in MODELS]


def config(work='bounded', role='development'):
    return dict(pool=dict(version=1, choices=[dict(p,id=str(i)) for i,p in enumerate(PAIRS)],
                          budget=dict(maxStarts=4)), available=PAIRS,
                task=dict(role=role, work=work, scope='export', risk='normal'))


def block(i):
    return dict(frozen='%064x'%i, date=date.today().isoformat(), role='review', scope='export',
                work='bounded', checks=['lost','duplicated'], unit='credits', trials=[
                    dict(p, evidence='%064x'%(10*i+j), confirmed=['lost'] if j==0 else ['lost','duplicated'],
                         partial=[], falsePositives=0, seconds=12, cost=j+1)
                    for j,p in enumerate(PAIRS)])


class Routing(unittest.TestCase):
    def cli(self, data, direct=False, bad=False):
        with tempfile.TemporaryDirectory() as folder:
            file=Path(folder)/'policy.json'
            file.write_text(json.dumps(data))
            cmd = (['aim_route.py','--repo',folder,'--routing',str(file)] if direct else
                   ['aim_orchestrate.py','choose','--input',str(file)])
            proc=subprocess.run([sys.executable,str(SCRIPTS/cmd[0]),*cmd[1:]],capture_output=True,text=True)
        if bad:
            self.assertNotEqual(proc.returncode,0,proc.stdout)
            self.assertIn('error',json.loads(proc.stderr))
            return
        self.assertEqual(proc.returncode,0,proc.stderr)
        result=json.loads(proc.stdout)
        if direct:
            self.assertEqual(result['route'],'direct')
            result=result['modelAdvice']
        self.assertFalse(result['authorityGranted'])
        return result

    def test_direct_and_native_policy_respect_current_authority_and_explicit_owner(self):
        for i,work in enumerate(('bounded','visual','integration','complex')):
            self.assertEqual(self.cli(config(work),direct=True)['pair'],PAIRS[i])
        data=config()
        data['task']['risk']='high'
        self.assertEqual(self.cli(data)['pair'], PAIRS[3])
        data['only']=PAIRS[1]
        data['current']=PAIRS[1]
        self.assertEqual(self.cli(data)['pair'],PAIRS[1])
        self.cli(dict(data,current=PAIRS[3]),bad=True)
        self.cli(dict(data,available=PAIRS[2:]),bad=True)
        future=dict(model='owner-specified-future-model',reasoningEffort='xhigh')
        data.update(only=future,current=future,available=[future])
        data['pool']['choices']=[dict(future,id='x')]
        self.assertEqual(self.cli(data)['pair'],future)
        self.cli(dict(data,available=[dict(future,reasoningEffort='high')]),bad=True)

    def test_misses_change_advice_without_turning_one_trial_into_a_ranking(self):
        data=config(role='review')
        data['comparisons']=[block(1)]
        advice=self.cli(data)
        self.assertEqual(advice['matchedBlocks'],1)
        self.assertEqual(advice['basis'],'challenge')
        self.assertIn('duplicated',advice['unresolvedChecks'])
        self.assertEqual(advice['pair'],PAIRS[3])
        data['comparisons'] += [block(2),block(3)]
        self.assertEqual(self.cli(data)['basis'],'paired')
        self.assertEqual(self.cli(data)['pair'],PAIRS[1])
        self.cli(dict(data,comparisons=[block(1)]*3),bad=True)
        self.cli(dict(data,comparisons=[dict(block(1),date='2050-01-01')]),bad=True)
        stale=(date.today()-timedelta(days=91)).isoformat()
        for change in [dict(scope='other'),dict(role='development'),dict(date=stale)]:
            result=self.cli(dict(data, comparisons=[dict(b,**change) for b in data['comparisons']]))
            self.assertEqual(result['matchedBlocks'],0)
            self.assertEqual(result['pair'],PAIRS[0])
        data['comparisons'][0]['trials'][0]['reasoningEffort']='high'
        self.assertNotEqual(self.cli(data)['basis'],'paired')

    def test_no_cheaper_substitution_when_high_risk_or_over_budget(self):
        data=config('complex')
        self.cli(dict(data,available=PAIRS[:1]),bad=True)
        data['pool']['budget']['costLimit']=dict(unit='credits',amount=6)
        self.cli(data,bad=True)
        data['estimates']={'3':dict(unit='credits',amount=7)}
        self.cli(data,bad=True)
        data['estimates']['3']['amount']=6
        self.assertEqual(self.cli(data)['modelSelection']['estimatedCost']['amount'],6)
        data['pool']['budget']['maxStarts']=0
        self.cli(data,bad=True)

    def test_untried_expert_can_challenge_a_miss_but_never_wins_the_comparison(self):
        data=config(role='review')
        cases=[block(i) for i in range(1,4)]
        for b in cases:
            b['trials'].pop()
        data.update(comparisons=cases)
        advice=self.cli(data)
        self.assertEqual(advice['basis'],'challenge')
        self.assertEqual(advice['pairedBlocks'],0)
        self.assertEqual(advice['matchedBlocks'],3)
        self.assertEqual(advice['unresolvedChecks'],['duplicated'])
        data.update(only=PAIRS[1],current=PAIRS[1])
        self.assertFalse(self.cli(data)['unresolvedChecks'])
        data.update(only=PAIRS[0],current=PAIRS[0])
        self.assertEqual(self.cli(data)['unresolvedChecks'],['duplicated'])

    def test_ambiguous_prices_and_contradictory_evidence_do_not_win(self):
        data=config(role='review')
        trials=[block(i) for i in range(1,4)]
        data['comparisons']=trials
        trials[0]['trials'][1]['cost']=None
        self.assertNotEqual(self.cli(data)['basis'],'paired')
        trials[0]['trials'][1]['partial']=['lost']
        self.cli(data,bad=True)

    def test_assessment_summary_retains_partial_unknown_and_cost(self):
        b=block(1)
        b['trials'][0].update(partial=['duplicated'],cost=None)
        proc=subprocess.run([sys.executable,str(SCRIPTS/'aim_orchestrate.py'),'compare'],
                            input=json.dumps(b),text=True,capture_output=True)
        self.assertEqual(proc.returncode,0,proc.stderr)
        row=json.loads(proc.stdout)['reviews'][0]
        self.assertEqual((row['demonstrated'],row['maximum']),(3,4))
        self.assertEqual(row['unconfirmed'],['duplicated'])
        self.assertIsNone(row['cost'])

    def test_bundled_contact_trial_is_a_counterexample_not_a_universal_rank(self):
        # Re-evaluate on the observation date even after its live preference expires.
        from unittest.mock import patch
        sys.path.insert(0,str(SCRIPTS))
        try:
            from aim_quality import routing
        finally:
            sys.path.pop(0)
        class FrozenDate(date):
            @classmethod
            def today(cls):
                return cls(2026,12,23)
        data=config(work='integration',role='review')
        data['task']['scope']='realtime-contact-motion'
        with patch.object(routing,'date',FrozenDate):
            advice=routing.choose(data)
            self.assertEqual(advice['basis'],'challenge')
            self.assertEqual(advice['pair'],PAIRS[3])
            self.assertEqual(advice['unresolvedChecks'],['correct-breakable-surface'])
            self.assertIn('adjacent',advice['counterexamples'][0])
            pin=routing.choose(dict(data,only=PAIRS[2],current=PAIRS[2]))
            self.assertEqual(pin['pair'],PAIRS[2])
            self.assertEqual(pin['counterexamples'],advice['counterexamples'])
            only=routing.choose(dict(data,only=PAIRS[3],current=PAIRS[3],available=[PAIRS[3]]))
            self.assertEqual(only['counterexamples'],advice['counterexamples'])
            data['task']['role']='development'
            self.assertEqual(routing.choose(data)['pair'],PAIRS[2])
            self.assertFalse(routing.choose(data)['counterexamples'])

    def test_actual_host_identity_prevents_parent_claiming_the_child_session(self):
        import os
        from unittest.mock import patch
        sys.path.insert(0,str(SCRIPTS))
        try:
            from aim_quality.scheduling import host_caller
        finally:
            sys.path.pop(0)
        coordinator='6fb60ef2-0977-4df2-859c-01f5ac9e18a9'
        with patch.dict(os.environ,CODEX_THREAD_ID='cda482d1-8b2b-4288-b680-7c002cd1a5b4'):
            self.assertNotEqual(host_caller(coordinator,coordinator),coordinator)
            self.assertEqual(host_caller('app','app'),'app')

    def test_first_class_coordinator_never_spends_a_child_start(self):
        data = config('integration', 'coordination')
        data['pool']['budget']['maxStarts'] = 0
        for direct in (False, True):
            decision = self.cli(data, direct=direct)
            self.assertEqual(decision['pair'], PAIRS[2])
            self.assertEqual(decision['coordinatorAction'], 'select_before_start')
            self.assertNotIn('modelSelection', decision)
        data.update(current=PAIRS[2])
        self.assertEqual(self.cli(data)['coordinatorAction'], 'keep_current')
        data['task']['risk'] = 'high'
        self.assertEqual(self.cli(data)['coordinatorAction'], 'handoff_required')
        self.assertEqual(self.cli(data)['pair'], PAIRS[3])
        data.update(current=PAIRS[3], only=PAIRS[3])
        data['task']['risk'] = 'normal'
        self.assertEqual(self.cli(data)['pair'], PAIRS[3])
        self.assertEqual(self.cli(data)['basis'], 'owner')
        self.cli(dict(data,available=PAIRS[:3]), bad=True)
        self.cli(dict(data,current=PAIRS[2]), bad=True)
        self.cli(dict(data,task=dict(data['task'],role='development')), bad=True)

    def test_coordinator_history_is_separate_from_development(self):
        data = config('bounded','coordination')
        data.update(comparisons=[block(1)])
        self.assertEqual(self.cli(data)['matchedBlocks'],0)
        data['comparisons'][0]['role']='coordination'
        self.assertEqual(self.cli(data)['matchedBlocks'],1)

    def test_choose_prices_the_coordinator_and_admits_review_from_the_reserve(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'meter.json'
            data=dict(unit='credits',asOf='demo',rates={'m':[1,1,1]},budgets={'total':100},
                      samples=[dict(session='lead',role='coordination',turn='t',model='m',
                                    inputTokens=65000000,cachedInputTokens=0,outputTokens=0)],
                      allocation=dict(reviewReserve=30,buffer=5))
            path.write_text(json.dumps(data))
            def choose(role, amount):
                policy=config('integration',role)
                policy['estimates']={'2':dict(unit='credits',amount=amount)}
                return subprocess.run([sys.executable,str(SCRIPTS/'aim_orchestrate.py'),
                    'choose','--usage',str(path)],input=json.dumps(policy),capture_output=True,text=True)
            for role in ('coordination','development'):
                self.assertIn('reserve',choose(role,1).stderr)
            self.assertEqual(json.loads(choose('review',30).stdout)['allocation']['available'],'30')
            self.assertIn('reserve',choose('review',30.0001).stderr)
            data['samples'][0]['inputTokens']=40000000
            path.write_text(json.dumps(data))
            self.assertEqual(json.loads(choose('coordination',25).stdout)['coordinatorAction'],'select_before_start')
