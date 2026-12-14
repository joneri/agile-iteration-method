"""Consequential controls for the frozen pilot, not tests of game implementations."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1]
SPEC=ROOT/'experiments/luna-sokoban'
sys.path.insert(0,str(SPEC))
import oracle
import inputs

class SokobanPilotTests(unittest.TestCase):
    def test_fixed_levels_are_solvable_and_progressive(self):
        levels=json.loads((SPEC/'levels.json').read_text())['levels'];lengths=[]
        self.assertEqual(len(levels),6)
        for level in levels:
            moves,_=oracle.solve(level['rows']);self.assertTrue(oracle.replay(level['rows'],moves)['won']);lengths.append(len(moves))
        self.assertEqual(lengths,sorted(set(lengths)))

    def test_illegal_chain_push_and_blocked_move_preserve_state(self):
        floors,_,state=oracle.parse(['########','#@$$ ..#','########'])
        self.assertEqual(oracle.step(floors,state,'R'),state)
        self.assertEqual(oracle.step(floors,state,'U'),state)
        with self.assertRaises(ValueError):oracle.replay(['#####','#@$.#','#####'],'U')

    def test_goal_under_player_and_box_is_retained(self):
        floors,goals,state=oracle.parse(['#######','#+*$  #','#     #','#######'])
        self.assertEqual(goals,frozenset({(1,1),(2,1)}))
        self.assertEqual(len(state[1]),2)

    def test_invalid_boards_reject(self):
        cases=[['###','##'],['###','# #','###'],['#####','#@@.#','#####'],['#####','#@$ #','#####'],['#####','#@?.#','#####'],[' @$. ']]
        for rows in cases:
            with self.subTest(rows=rows),self.assertRaises(ValueError):oracle.parse(rows)

    def test_stage1_actual_input_fixture_hides_future_and_evaluator_answers(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);inputs.stage_inputs(SPEC,out,'phase1')
            self.assertEqual({p.name for p in out.iterdir()},{'brief.md','levels.json','rubric.json'})
            blob=(out/'rubric.json').read_text().lower()
            self.assertNotIn('replay',blob);self.assertNotIn('p2-',blob);self.assertNotIn('phase2',blob)
            self.assertEqual((out/'brief.md').read_bytes(),(SPEC/'brief.md').read_bytes())

    def test_followup_only_after_staging_second_phase(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);inputs.stage_inputs(SPEC,out,'phase1');self.assertFalse((out/'follow-up.md').exists())
            with self.assertRaises(ValueError):inputs.stage_inputs(SPEC,out,'phase2')
            second=out/'next';inputs.stage_inputs(SPEC,second,'phase2');self.assertEqual((second/'follow-up.md').read_bytes(),(SPEC/'follow-up.md').read_bytes())

    def test_stale_input_directory_cannot_leak_evaluator_or_followup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'follow-up.md').write_text('must not leak')
            with self.assertRaises(ValueError):inputs.stage_inputs(SPEC,p,'phase1')

    def test_weights_and_stable_matrix_are_consistent(self):
        r=json.loads((SPEC/'rubric.json').read_text());ids=[x['id'] for x in r['requirementMatrix']]
        self.assertEqual(len(ids),len(set(ids)))
        for key in ('phase1','phase2','codeQuality'):
            self.assertEqual(sum(d['maximum'] for d in r[key]['dimensions']),100)
        dims={d['id'] for key in ('phase1','phase2') for d in r[key]['dimensions']}
        self.assertTrue(all(x['dimension'] in dims for x in r['requirementMatrix']))

if __name__=='__main__':unittest.main()

# Load the controller by path: it is not installed into the method or global skill set.
spec=importlib.util.spec_from_file_location('sokoban_pilot_controller',SPEC/'run.py')
pilot=importlib.util.module_from_spec(spec);spec.loader.exec_module(pilot)

class ControllerBoundaryTests(unittest.TestCase):
    def write_session(self,root,name,model='gpt-6-luna',effort='high',usage=None,context=True):
        rows=[{'type':'session_meta','payload':{'id':name}}]
        if context:rows.append({'type':'turn_context','payload':{'model':model,'effort':effort}})
        if usage is not None:rows.append({'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':usage}}})
        (Path(root)/(name+'.jsonl')).write_text('\n'.join(json.dumps(x) for x in rows)+'\n')

    def test_startup_header_is_not_a_wrong_model_but_final_unknown_rejects(self):
        with tempfile.TemporaryDirectory() as d:
            self.write_session(d,'starting',context=False)
            self.assertEqual(pilot.audit_sessions(d,final=False)['violations'],[])
            self.assertFalse(pilot.audit_sessions(d)['allAgentClientModelVerified'])

    def test_child_cannot_silently_substitute_model_or_effort(self):
        with tempfile.TemporaryDirectory() as d:
            self.write_session(d,'root');self.write_session(d,'child',model='gpt-6-astra')
            report=pilot.audit_sessions(d);self.assertFalse(report['allAgentClientModelVerified'])
            self.assertEqual(report['violations'][0]['session'],'child')
        with tempfile.TemporaryDirectory() as d:
            self.write_session(d,'child',effort='medium');self.assertFalse(pilot.audit_sessions(d)['allAgentClientModelVerified'])

    def test_all_agent_tokens_do_not_drop_children_or_count_cached_twice(self):
        with tempfile.TemporaryDirectory() as d:
            self.write_session(d,'root',usage={'input_tokens':7,'cached_input_tokens':3,'output_tokens':2,'reasoning_output_tokens':1,'total_tokens':9})
            self.write_session(d,'child',usage={'input_tokens':5,'cached_input_tokens':2,'output_tokens':1,'reasoning_output_tokens':1,'total_tokens':6})
            usage=pilot.audit_sessions(d)['allAgentTokens'];self.assertEqual(usage['input_tokens'],12);self.assertEqual(usage['total_tokens'],15)
            self.write_session(d,'unreported');self.assertIsNone(pilot.audit_sessions(d)['allAgentTokens'])

    def assessment(self):
        r=json.loads((SPEC/'rubric.json').read_text())
        a={'requirements':[{'id':x['id'],'status':'pass','evidence':'Synthetic fixture observation','limitations':[]} for x in r['requirementMatrix'] if x['phase']=='phase1'], 'criticalFailures':[],'limitations':[]}
        for key,source in [('product','phase1'),('codeQuality','codeQuality')]:a[key]={x['id']:{'points':x['maximum'],'status':'pass','evidence':'Synthetic fixture observation','limitations':[]} for x in r[source]['dimensions']}
        return r,a

    def test_scores_require_every_criterion_and_keep_unknowns_unknown(self):
        rubric,a=self.assessment();self.assertTrue(pilot.score_validate(a,rubric,'phase1'))
        a['requirements'][0]['status']='not_observed';a['requirements'][0]['limitations']=['Fixture lacks observation']
        with self.assertRaises(ValueError):pilot.score_validate(a,rubric,'phase1')
        a['product']['P1-GAME'].update(points=None,status='not_observed');self.assertTrue(pilot.score_validate(a,rubric,'phase1'))
        a['requirements'].pop()
        with self.assertRaises(ValueError):pilot.score_validate(a,rubric,'phase1')

    def test_snapshot_rejects_existing_output_and_input_symlinks(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/'src';src.mkdir();(src/'product.js').write_text('first')
            pilot.snapshot(src,root/'saved')
            (src/'product.js').write_text('second')
            with self.assertRaises(ValueError):pilot.snapshot(src,root/'saved')
            self.assertEqual((root/'saved/product.js').read_text(),'first')
            (src/'link').symlink_to(root/'saved/product.js')
            with self.assertRaises(ValueError):pilot.inventory(src)

class FinalHarnessControls(unittest.TestCase):
    def test_partial_live_log_does_not_hide_later_wrong_child_model(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'child.jsonl';p.write_bytes(b'{"type":"turn_context",')
            watcher=pilot.ModelWatcher(d,'gpt-6-luna','high');self.assertEqual(watcher.check(),[])
            with p.open('ab') as out:out.write(b'"payload":{"model":"gpt-6-astra","effort":"high"}}\n')
            self.assertEqual(watcher.check()[0]['model'],'gpt-6-astra')
            self.assertEqual(watcher.check(),[])

    def test_auth_cleanup_never_changes_external_credential(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);external=root/'existing-login';external.write_text('synthetic-outside-login')
            home=root/'trial/home';(home/'.codex').mkdir(parents=True)
            (home/'.codex/auth.json').write_text('');(home/'.codex/auth.json.tmp').write_text('synthetic-scratch')
            pilot.scrub_auth(home)
            self.assertFalse(any((home/'.codex').glob('auth*')))
            self.assertEqual(external.read_text(),'synthetic-outside-login')

    def test_output_inside_its_source_is_rejected_before_copy_or_agent_start(self):
        with self.assertRaises(ValueError):pilot.prepare(SPEC/'must-not-create','unused','unused','unused')
        self.assertFalse((SPEC/'must-not-create').exists())

    def test_phase2_checks_every_original_behavior(self):
        r=json.loads((SPEC/'rubric.json').read_text())
        phase1={x['id'] for x in r['requirementMatrix'] if x['phase']=='phase1'}
        kept={x['id'].removeprefix('P2-KEEP-') for x in r['requirementMatrix'] if x['id'].startswith('P2-KEEP-')}
        self.assertEqual(phase1,kept)

class BaselineAnchorTests(unittest.TestCase):
    def test_candidate_and_paired_baseline_cannot_be_replaced_with_their_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);run={'id':'run-01','anonymous':{'phase1':'artifact-100','phase2':'artifact-101'}}
            for stage in ('phase1','phase2'):
                original=out/'runs/run-01'/stage/'source';original.mkdir(parents=True);(original/'game.js').write_text('original '+stage)
                pilot.save(original.parent/'source-manifest.json',pilot.inventory(original))
                anon=out/'anonymous'/run['anonymous'][stage];pilot.copy_tree(original,anon/'source',omit=())
                pilot.save(anon/'manifest.json',{'stage':stage,'files':pilot.inventory(anon/'source')})
                self.assertEqual(pilot.anchored_source(out,run,stage),anon/'source')
            # Coordinated edits to the paired baseline plus colocated metadata still reject.
            baseline=out/'anonymous/artifact-100';(baseline/'source/game.js').write_text('replacement')
            pilot.save(baseline/'manifest.json',{'stage':'phase1','files':pilot.inventory(baseline/'source')})
            with self.assertRaises(ValueError):pilot.anchored_source(out,run,'phase1')
            self.assertTrue(pilot.anchored_source(out,run,'phase2').exists())
