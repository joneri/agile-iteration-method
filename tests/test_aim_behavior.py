"""End-to-end observations with a real CLI consumer and no Story ledger."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / 'skills/agile-iteration-method/scripts/aim_orchestrate.py'


class Behavior(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.source = self.repo / 'receipt.py'
        self.source.write_text('def total(channel, saved): return 100 if saved else 80\n')

    def run_cli(self, action, data, *args, reject=None):
        p = subprocess.run([sys.executable, str(CLI), action, '--repo', str(self.repo), *args],
                           text=True, capture_output=True, input=json.dumps(data), timeout=10)
        if reject:
            self.assertEqual(p.returncode, 2, p.stdout)
            self.assertRegex(json.loads(p.stderr)['error'], reject)
            return
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout)
        self.assertFalse(result['authorityGranted'])
        return result

    def test_real_consumer_fails_on_reopen_then_passes_for_both_channels(self):
        spec = dict(behaviorAxes={'channel':['email','print'], 'state':['new','saved']})
        expected = self.run_cli('coverage', spec)
        self.assertFalse(expected['verified'])
        ids = expected['behaviorCases']
        self.assertEqual(len(ids), 4)
        self.assertIn('channel=print | state=saved', ids)
        (self.repo/'exercise.py').write_text(
            "from receipt import total\nimport json\n"
            "print(json.dumps({f'channel={c} | state={s}':total(c,s=='saved') "
            "for c in ['email','print'] for s in ['new','saved']}))\n")
        command = ['--check',sys.executable,'-B','exercise.py']
        paths = ['receipt.py','exercise.py']
        data = dict(sourcePaths=paths, cases=[dict(id=k,method='Reopen receipt',expected=80) for k in ids])
        red = self.run_cli('probe', data, *command)
        self.assertEqual(red['failed'], [ids[1],ids[3]])
        self.source.write_text("def total(channel,saved): return 100 if saved and channel=='print' else 80\n")
        half = self.run_cli('probe', data, *command)
        self.assertEqual(half['failed'], [ids[3]])
        goal = dict(spec, sourcePaths=paths, regressions={k:red['sources'] for k in red['failed']})
        self.run_cli('coverage', dict(goal, evidence=[red['evidence'],half['evidence']]), reject='print')
        self.source.write_text('def total(channel,saved): return 80\n')
        green = self.run_cli('probe', data, *command)
        self.assertFalse(green['failed'])
        self.run_cli('coverage', dict(goal, evidence=[green['evidence']]), reject='regression')
        result = self.run_cli('coverage', dict(goal, evidence=[red['evidence'],green['evidence']]))
        self.assertTrue(result['verified'])
        self.assertFalse((self.repo/'.aim/product-backlog.json').exists())
        (self.repo/red['evidence']['path']).write_text('tampered')
        self.run_cli('coverage', dict(goal, evidence=[red['evidence'],green['evidence']]), reject='hash|match|changed')

    def test_bad_runner_and_invalid_cases_never_count_as_regressions(self):
        data = dict(sourcePaths=['receipt.py'],cases=[dict(id='F1', method='Read total',expected=10)])
        for code, error in [('raise SystemExit(1)','crash'), ('print("{}")','one observed'),
                            ('open("receipt.py","w").write("edited");print(\'{"F1":10}\')','changed')]:
            self.run_cli('probe', data, '--check', sys.executable, '-c', code, reject=error)
        self.run_cli('coverage', dict(behaviorAxes={'channel':['email','EMAIL']}), reject='Duplicate')
        self.run_cli('coverage', dict(behaviorAxes={'channel':[True]}), reject='behavior label')
        self.run_cli('coverage', dict(behaviorAxes={'a':list(map(str,range(257)))}), reject='meaningful')

    def test_scope_detects_overwrite_of_preexisting_untracked_file_and_deletion(self):
        personal = self.repo/'notes.txt'
        personal.write_text('private')
        baseline = self.run_cli('scope', {'paths':['receipt.py']})['baseline']
        data = dict(paths=['receipt.py'],baseline=baseline)
        self.assertFalse(self.run_cli('scope', data)['outside'])
        personal.write_text('changed')
        self.assertEqual(self.run_cli('scope', data)['outside'], ['notes.txt'])
        personal.unlink()
        self.assertEqual(self.run_cli('scope', data)['outside'], ['notes.txt'])

    def test_git_delta_includes_commits_and_changes_inside_a_dirty_index(self):
        def git(*args):
            subprocess.run(['git', '-c', 'user.email=test@example.org', '-c', 'user.name=Test', *args],
                           cwd=self.repo, capture_output=True, check=True)

        git('init', '-q')
        path = self.repo / 'old name.txt'
        path.write_text('base')
        git('add', path.name)
        git('commit', '-qm', 'base')
        path.write_text('staged 1')
        git('add', path.name)
        path.write_text('unchanged worktree')
        data = dict(paths=['receipt.py'])
        data['baseline'] = self.run_cli('scope', data)['baseline']
        path.write_text('staged 2')
        git('add', path.name)
        path.write_text('unchanged worktree')
        self.assertEqual(self.run_cli('scope', data)['outside'], [path.name])
        git('mv', path.name, 'renamed.txt')
        git('commit', '-qam', 'renamed')
        self.assertEqual(self.run_cli('scope', data)['outside'], [path.name, 'renamed.txt'])

    def test_same_command_different_channel_cannot_prove_a_print_fix(self):
        self.source.write_text('def amount(channel): return 100 if channel=="print" else 80\n')
        fixture = self.repo/'channel'
        fixture.write_text('print')
        runner = self.repo/'observe.py'
        runner.write_text('from receipt import amount\nimport json, pathlib\n'
                          'print(json.dumps({"discount":amount(pathlib.Path("channel").read_text())}))\n')
        cmd = ['--check', sys.executable, '-B', 'observe.py']
        data = dict(sourcePaths=['receipt.py'], cases=[dict(id='discount', method='Reopen', expected=80)])
        def measure(**changes):
            return self.run_cli('probe', dict(data, **changes), *cmd)
        def check(old, new, **args):
            return self.run_cli('coverage', dict(sourcePaths=['receipt.py'], regressions={'discount':old['sources']},
                                                evidence=[old['evidence'], new['evidence']]), **args)
        red = measure()
        (self.repo/'.aim/replay.log').write_text('100')
        log = measure(sourcePaths=['.aim/replay.log'])
        fixture.write_text('screen')
        screen = measure()
        check(red, screen, reject='regression')
        check(log, screen, reject='regression')
        self.source.write_text(self.source.read_text()+'# unrelated\n')
        check(red, measure(), reject='regression')
        fixture.write_text('print')
        self.source.write_text('def amount(channel): return 80\n')
        green = measure()
        self.assertTrue(check(red, green)['verified'])
        fixture.write_text('screen')
        check(red, green, reject='stale')
        fixture.write_text('print')
        runner.write_text(runner.read_text()+'# changed\n')
        check(red, measure(), reject='regression')

    def test_explicit_inputs_allow_parallel_edits_but_not_a_changed_fixture(self):
        (self.repo/'price').write_text('80')
        data = dict(sourcePaths=['receipt.py'], inputPaths=['price'], conditions={'mode':'print'},
                    cases=[dict(id='print', method='Reopen', expected=80)])
        cmd = ['--check',sys.executable,'-B','-c',
               'import json,receipt; print(json.dumps({"print":receipt.total("print",True)}))']
        red = self.run_cli('probe',data,*cmd)
        self.source.write_text('def total(channel, saved): return 80\n')
        (self.repo/'unrelated').write_text('sibling')
        def check(data, **kwargs):
            green = self.run_cli('probe',data,*cmd)
            return self.run_cli('coverage',dict(sourcePaths=['receipt.py'],regressions={'print':red['sources']},
                                   evidence=[red['evidence'],green['evidence']]),**kwargs)
        self.assertTrue(check(data)['verified'])
        check(dict(data,conditions={'mode':'screen'}),reject='regression')
        (self.repo/'price').write_text('100')
        check(data,reject='regression')
        self.run_cli('probe',dict(data,inputPaths=['../secret']),*cmd,reject='relative|source|path')

    def test_declarations_are_not_verified_execution(self):
        report = self.run_cli('probe',dict(sourcePaths=['receipt.py'],cases=[
            dict(id='print',method='Read',expected=80,observed=80)]))
        result = self.run_cli('coverage',dict(sourcePaths=['receipt.py'],behaviorCases=['print'],
                                              evidence=[report['evidence']]))
        self.assertFalse(result['verified'])
        self.assertEqual(result['manualCases'],['print'])

    def test_unrelated_command_cannot_upgrade_a_manual_replay(self):
        case = dict(id='save',method='Open',expected=80)
        def observe(value):
            return self.run_cli('probe',dict(sourcePaths=['receipt.py'],cases=[dict(case,observed=value)]))
        red = observe(100)
        self.source.write_text('def total(channel, saved): return 80\n')
        green = observe(80)
        other = self.run_cli('probe', dict(sourcePaths=['receipt.py'],cases=[dict(case,method='Other')]),
                            '--check',sys.executable,'-c','print(\'{"save":80}\')')
        result = self.run_cli('coverage',dict(sourcePaths=['receipt.py'],regressions={'save':red['sources']},
            evidence=[red['evidence'],green['evidence'],other['evidence']]))
        self.assertFalse(result['verified'])
        self.assertEqual(result['manualCases'],['save'])
