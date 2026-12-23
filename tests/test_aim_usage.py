"""Replay anonymized counters and check the portable cost command."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / 'skills/agile-iteration-method/scripts/aim_orchestrate.py'


def replay():
    # Frozen Standard tariff and observed counters. No session IDs, logs or source.
    data = dict(unit='credits', asOf='2026-12-22 Standard',
                rates=dict(astra=[200,10,1000], luna=[2.5,.25,12.5], sol=[50,2.5,250]),
                budgets=dict(coordination=40, development=30, review=50, total=120))
    rows = [('coordination','astra',18422023,18245864,28614),
            ('review','astra',781640,696389,2821),
            ('development','luna',17366540,17049941,83282),
            ('development','luna',14076083,13819035,92492)]
    return dict(data, samples=[dict(role=r, session=str(i), turn='batch', model=m, inputTokens=n,
                                    cachedInputTokens=c, outputTokens=o)
                               for i,(r,m,n,c,o) in enumerate(rows)])


class Usage(unittest.TestCase):
    def usage(self, data, *options, bad=False):
        run = subprocess.run([sys.executable,str(CLI),'usage',*options], input=json.dumps(data),
                             capture_output=True, text=True, timeout=10)
        if bad:
            self.assertEqual(run.returncode,2)
            self.assertIn('error',json.loads(run.stderr))
            return
        self.assertEqual(run.returncode,0,run.stderr)
        return json.loads(run.stdout)

    def test_one_run_keeps_the_receiving_thread_and_its_missing_turns(self):
        data=replay()
        rows=data['samples']
        rows.append(dict(rows[0],role='handoff',session='origin'))
        turns=[{k:r[k] for k in ('role','session','turn')} for r in rows]
        data['run']=dict(coordinatorSession='0',receivingSession='origin',turns=turns)
        result=self.usage(data)
        self.assertEqual(result['coverage'],'declared_turns')
        self.assertEqual(result['team']['estimated'],'284.4880665')
        self.assertEqual(result['total']['estimated'],'530.7925065')
        rows.pop()
        result=self.usage(data)
        self.assertEqual(result['coverage'],'missing_counters')
        self.assertIsNone(result['total']['estimated'])
        self.assertEqual(result['total']['knownEstimate'],'284.4880665')
        self.assertIn('handoff:missing_counters',result['signals'])
        self.usage(dict(data,run=dict(data['run'],coordinatorSession='another')),bad=True)
        self.usage(dict(data,run=dict(data['run'],turns=turns[:-1])),bad=True)
        self.usage(dict(data,run=dict(data['run'],turns=turns[1:])),bad=True)

    def test_frozen_role_totals_duplicate_snapshot_and_price_scenario(self):
        data = replay()
        data['samples'] += data['samples'][:1]
        result = self.usage(data)
        self.assertEqual(result['total']['tokens'],50853495)
        self.assertEqual(result['total']['estimated'],'284.4880665')
        self.assertEqual(result['roles']['coordination']['estimated'],'246.30444')
        self.assertIsNone(result['total']['reportedCost'])
        self.assertIn('coordination_exceeds_development', result['signals'])
        self.assertIn('total:over_budget', result['signals'])
        data['samples'][0]['model'] = 'sol'
        self.assertEqual(self.usage(data)['total']['estimated'],'99.7597365')

    def test_unknowns_do_not_become_zero_or_unearned_budget(self):
        data = replay()
        data['rates'].pop('luna')
        for row in data['samples'][:2]:
            row['reportedCost'] = 10
        result = self.usage(data)
        self.assertIsNone(result['total']['estimated'])
        self.assertIsNone(result['total']['reportedCost'])
        self.assertEqual(result['roles']['review']['reportedCost'],'10')
        self.assertNotIn('coordination_exceeds_development', result['signals'])
        data['samples'] = []
        self.assertIsNone(self.usage(data)['total']['tokens'])

    def test_reported_amounts_have_priority_even_without_a_tariff(self):
        data = replay()
        data['rates'] = {}
        for row, price in zip(data['samples'], [80,27,1,1]):
            row['reportedCost'] = price
        result = self.usage(data)
        self.assertIn('coordination_exceeds_development', result['signals'])
        self.assertEqual(result['comparisonBasis'], 'reportedCost')
        data['samples'][0]['reportedCost'] = 0
        self.assertNotIn('coordination_exceeds_development', self.usage(data)['signals'])

    def test_monotone_counters_no_double_charge_or_role_reassignment(self):
        data = replay()
        row = data['samples'][0]
        data['samples'].insert(0,dict(row, inputTokens=11,cachedInputTokens=10,outputTokens=2))
        self.assertEqual(self.usage(data)['total']['tokens'],50853495)
        for change in (dict(inputTokens=True),dict(outputTokens=-1),dict(cachedInputTokens=0),
                       dict(role='review'),dict(model='other'),dict(inputTokens=1),dict(reportedCost=-1)):
            self.usage(dict(data,samples=data['samples']+[dict(row,**change)]),bad=True)

    def test_read_only_scoped_codex_turn_ignores_prompts_prior_and_next_turns(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder)/'usage.jsonl'
            def count(n,c,o):
                return dict(type='event_msg', payload=dict(type='token_count',info=dict(
                    total_token_usage=dict(input_tokens=n,cached_input_tokens=c,output_tokens=o,
                                           reasoning_output_tokens=1,total_tokens=n+o))))
            def turn(t):
                return dict(type='turn_context',payload=dict(turn_id=t,model='astra'))
            rows = [dict(type='session_meta',payload=dict(id='s')),turn('other'),count(50,40,2),
                    turn('t'),count(70,55,4),turn('t'),count(70,55,4),count(80,60,5),
                    turn('next'),count(90,70,9)]
            log.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            data = dict(replay(),samples=[])
            def read(session='s', key='t', bad=False):
                return self.usage(data,'--codex-turn','coordination',session,key,str(log),bad=bad)
            result = read()
            self.assertEqual(result['total']['tokens'],33)
            self.assertEqual(result['total']['estimated'],'0.0052')
            self.assertIsNone(result['roles']['development']['estimated'])
            read('bad',bad=True)
            read(key='absent',bad=True)
            rows[2:2] = [turn('idle'),turn('other')]
            log.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            idle = read(key='idle')
            self.assertIsNone(idle['total']['tokens'])
            self.assertEqual(idle['roles']['coordination']['unmeasuredTurns'],1)
            self.assertEqual(idle['coverage'], 'missing_counters')
            rows.insert(7,count(2,1,1))
            log.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            read(bad=True)

    def test_unknown_followup_keeps_known_cost_floor(self):
        first = dict(replay()['samples'][0],reportedCost=80)
        follow = dict(first,outputTokens=40000,reportedCost=None)
        data = dict(replay(),rates={},samples=[first,follow])
        result = self.usage(data)
        self.assertIsNone(result['total']['reportedCost'])
        self.assertIn('coordination:over_budget',result['signals'])
        self.assertEqual(result['total']['reportedCostFloor'],'80')
        data['samples'].append(dict(follow,reportedCost=1))
        self.usage(data,bad=True)

    def test_duplicate_export_cannot_overwrite_observed_turn(self):
        with tempfile.TemporaryDirectory() as folder:
            def export(name,n,model='astra'):
                file = Path(folder)/name
                rows = [dict(type='session_meta',payload=dict(id='s')),
                        dict(type='turn_context',payload=dict(turn_id='t',model=model)),
                        dict(type='event_msg',payload=dict(type='token_count',info=dict(
                            total_token_usage=dict(input_tokens=n,cached_input_tokens=0,output_tokens=0))))]
                file.write_text(''.join(json.dumps(row)+'\n' for row in rows))
                return ['--codex-turn','coordination','s','t',str(file)]
            data = dict(replay(),samples=[])
            first = export('a',80)
            for other in (export('b',1),export('c',80,'different'),export('d',0)):
                self.usage(data,*first,*other,bad=True)
            self.assertEqual(self.usage(data,*first,*first)['total']['tokens'],80)

    def test_team_budget_is_separate_from_fresh_context_handoff(self):
        rows = [('handoff','astra',1920331,1703352,3970),
                ('coordination','sol',4421203,4302716,18034),
                ('development','luna',66291225,65606434,240508),
                ('review','astra',1444720,1341797,15207)]
        data = dict(replay(), budgets=dict(team=100,total=150), samples=[
            dict(role=r,session=str(i),turn='sample',model=m,inputTokens=n,cachedInputTokens=c,outputTokens=o)
            for i,(r,m,n,c,o) in enumerate(rows)])
        output = self.usage(data)
        self.assertEqual(output['team']['estimated'],'91.519146')
        self.assertEqual(output['roles']['handoff']['estimated'],'64.39932')
        self.assertEqual(output['total']['estimated'],'155.918466')
        self.assertIn('total:over_budget',output['signals'])
        self.assertIn('team:near_budget',output['signals'])
        self.assertIn('handoff_exceeds_coordination_and_development',output['signals'])
        data['samples'][0]['model']='other'
        unknown = self.usage(data)
        self.assertIsNone(unknown['total']['estimated'])
        self.assertEqual(unknown['team']['estimated'],'91.519146')
        self.assertNotIn('handoff_exceeds_coordination_and_development',unknown['signals'])

    def test_reassign_unused_credit_and_protect_review_and_final_report(self):
        data=dict(unit='credits',asOf='demo',rates={'unit':[1,1,1]},budgets={'total':100},
                  allocation=dict(buffer=5,reviewReserve=35,outstanding={}),samples=[])
        def cost(role,amount):
            data['samples'].append(dict(session=role,role=role,turn='one',model='unit',
                                        inputTokens=amount*1000000,cachedInputTokens=0,outputTokens=0))
        cost('handoff',10)
        cost('coordination',8)
        cost('development',24)
        # The writer reached the old test harness cap, but there is still room.
        allocation=self.usage(data)['allocation']
        self.assertEqual(allocation['availableForWork'],'18')
        self.assertEqual(allocation['availableForReview'],'53')
        data['allocation']['outstanding']={'development':dict(role='development',remaining=12)}
        self.assertEqual(self.usage(data)['allocation']['availableForWork'],'6')
        data['samples'][-1]['inputTokens']+=3000000
        data['allocation']['outstanding'].clear()
        self.assertEqual(self.usage(data)['allocation']['availableForWork'],'15')
        cost('review',20)
        self.assertEqual(self.usage(data)['allocation']['protectedReview'],'15')
        self.assertEqual(self.usage(data)['allocation']['availableForWork'],'15')
        data['samples'][0]['reportedCost']=29
        allocation=self.usage(data)['allocation']
        self.assertEqual(allocation['availableForWork'],'0')
        self.assertEqual(allocation['availableForReview'],'11')
        self.assertEqual(allocation['action'],'protect_review')
        data['samples'][0]['reportedCost']=40
        self.assertEqual(self.usage(data)['allocation']['action'],'pause')
        data['rates']={}
        allocation=self.usage(data)['allocation']
        self.assertIsNone(allocation['availableForWork'])
        self.assertEqual(allocation['action'],'reconcile')
        self.usage(dict(data,budgets={}),bad=True)
        self.usage(dict(data,allocation=dict(data['allocation'],buffer=-1)),bad=True)
