"""Security boundaries for the explicit CLI probe and the real integrated Git check."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_aim_isolation import ROOT, git, init, write
from aim_quality import isolation

CLI = ROOT / 'scripts/aim_orchestrate.py'
MARKER = 'fixture-value-not-for-publication'


class CheckExecution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        (self.repo / 'item').write_text('sample')
        self.data = dict(sourcePaths=['item'], cases=[dict(id='seen', method='Read fixture', expected=False)])

    def probe(self, code, *flags, reject=False):
        env = dict(os.environ, AIM_TEST_PRIVATE=MARKER, GIT_TEST_PRIVATE=MARKER)
        result = subprocess.run([sys.executable, str(CLI), 'probe', '--repo', str(self.repo),
                                 *flags, '--check', sys.executable, '-c', code],
                                env=env, input=json.dumps(self.data), text=True, capture_output=True, timeout=10)
        self.assertNotIn(MARKER, result.stdout + result.stderr)
        self.assertEqual(result.returncode, 2 if reject else 0, result.stdout + result.stderr)
        return json.loads(result.stderr if reject else result.stdout)

    def test_probe_filters_ambient_values_before_recording_observations(self):
        result = self.probe('import json, os; print(json.dumps({"seen": '
                            'any(k in os.environ for k in ("AIM_TEST_PRIVATE", "GIT_TEST_PRIVATE"))}))')
        self.assertEqual(result['failed'], [])
        record = json.loads((self.repo / result['evidence']['path']).read_bytes())
        self.assertIs(record['cases'][0]['observed'], False)

    def test_stderr_counts_even_with_good_stdout(self):
        result = self.probe('import sys; sys.stderr.write("x" * 1000001); print(\'{"seen":false}\')',
                            reject=True)
        self.assertIn('output', result['error'])
        self.assertFalse((self.repo / '.aim').exists())

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_candidate_rejected_without_output_leak_then_retried(self):
        (self.repo / 'item').unlink()
        init(self.repo)
        base = git(self.repo, 'rev-parse', 'HEAD')
        worker = Path(isolation.prepare(self.repo, 'writer', ['a'])['path'])
        write(worker, 'a', 'updated')
        with self.assertRaisesRegex(ValueError, 'check') as err:
            isolation.integrate(self.repo, 'writer', [sys.executable, '-c',
                                f'print({MARKER!r}); raise SystemExit(1)'])
        self.assertNotIn(MARKER, str(err.exception))
        self.assertEqual(git(self.repo, 'rev-parse', 'HEAD'), base)
        self.assertEqual((worker / 'a').read_text(), 'updated')
        with patch.dict(os.environ, AIM_TEST_PRIVATE=MARKER):
            result = isolation.integrate(self.repo, 'writer', [sys.executable, '-c',
                                         'import os; assert "AIM_TEST_PRIVATE" not in os.environ'])
        self.assertEqual(git(self.repo, 'rev-parse', 'HEAD'), result['verifiedHead'])

    def test_required_sandbox_does_not_fall_back(self):
        code = 'open("unexpected", "w").close(); print(\'{"seen":false}\')'
        for flags in (['--require-sandbox'], ['--sandbox-launcher', str(self.repo / 'absent')]):
            result = self.probe(code, *flags, reject=True)
            self.assertIn('sandbox', result['error'])
            self.assertFalse((self.repo / 'unexpected').exists())

    @unittest.skipUnless(os.name == 'posix', 'executable fixture uses a POSIX script')
    def test_explicit_host_wrapper_receives_exact_arguments(self):
        with tempfile.TemporaryDirectory() as supervisor:
            wrapper = Path(supervisor) / 'run'
            wrapper.write_text('#!/bin/sh\nexport AIM_TEST_WRAPPED=1\nexec "$@"\n')
            wrapper.chmod(0o700)
            result = self.probe('import json, os; print(json.dumps({"seen": '
                                'os.environ.get("AIM_TEST_WRAPPED") != "1"}))',
                                '--require-sandbox', '--sandbox-launcher', str(wrapper))
            self.assertEqual(result['failed'], [])

    def test_timeout_and_combined_output_limit(self):
        from aim_quality import execution
        with patch.object(execution, 'TIMEOUT_SECONDS', .2):
            with self.assertRaisesRegex(ValueError, 'timed out'):
                execution.run_check(self.repo, [sys.executable, '-c', 'import time; time.sleep(5)'])
        with patch.object(execution, 'MAX_OUTPUT_BYTES', 8):
            cmd = [sys.executable, '-c', 'import sys; sys.stderr.write("0123"); sys.stdout.write("4567")']
            self.assertEqual(execution.run_check(self.repo, cmd), b'4567')
            with self.assertRaisesRegex(ValueError, 'output limit'):
                execution.run_check(self.repo, [*cmd[:-1], cmd[-1] + '; print()'])

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_unknown_stop_preserves_probe_until_matching_host_confirmation(self):
        (self.repo / 'item').unlink()
        init(self.repo)
        worker = Path(isolation.prepare(self.repo, 'writer', ['a'])['path'])
        write(worker, 'a', 'updated')
        check = [sys.executable, '-c', 'pass']
        folder = isolation._folder(self.repo, 'writer')
        with patch('aim_quality.execution._stop', side_effect=OSError('host unavailable')):
            with self.assertRaisesRegex(ValueError, 'termination'):
                isolation.integrate(self.repo, 'writer', check)
        self.assertTrue((folder / 'probe').is_dir())
        pending = isolation._read(folder)['pendingProbe']
        with self.assertRaisesRegex(ValueError, 'host'):
            isolation.integrate(self.repo, 'writer', check)
        with self.assertRaisesRegex(ValueError, 'host'):
            isolation.integrate(self.repo, 'writer', check, stopped_probe='other')
        self.assertEqual((self.repo / 'a').read_text(), 'one')
        self.assertEqual((folder / 'probe/a').read_text(), 'updated')
        self.assertEqual((worker / 'a').read_text(), 'updated')
        isolation.integrate(self.repo, 'writer', check, stopped_probe=pending)
        self.assertEqual((self.repo / 'a').read_text(), 'updated')
        self.assertFalse((folder / 'probe').exists())
        self.assertNotIn('pendingProbe', isolation._read(folder))
        with self.assertRaisesRegex(ValueError, 'host'):
            isolation.integrate(self.repo, 'writer', check, stopped_probe=pending)

    @unittest.skipUnless(os.name == 'posix', 'requires a POSIX process group')
    def test_cancelling_cli_releases_descendant_lock_before_return(self):
        import fcntl
        import time

        child = ('import fcntl, pathlib, time; f=open("child.lock","w"); '
                 'fcntl.flock(f,fcntl.LOCK_EX); pathlib.Path("ready").touch(); time.sleep(4)')
        check = ('import subprocess, sys; '
                 f'subprocess.run([sys.executable, "-c", {child!r}])')
        request = self.repo / 'request.json'
        request.write_text(json.dumps(self.data))
        cli = [sys.executable, str(CLI), 'probe', '--repo', str(self.repo),
               '--input', str(request), '--check', sys.executable, '-c', check]
        result = subprocess.Popen(cli, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            end = time.monotonic() + 5
            while not (self.repo / 'ready').exists() and time.monotonic() < end:
                time.sleep(.02)
            self.assertTrue((self.repo / 'ready').exists())
            result.terminate()
            self.assertNotEqual(result.wait(timeout=5), 0)
            with (self.repo / 'child.lock').open() as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertFalse((self.repo / '.aim').exists())
        finally:
            if result.poll() is None:
                result.kill()
                result.wait()

    def test_startup_and_parse_errors_omit_raw_data(self):
        from aim_quality import execution
        with self.assertRaisesRegex(ValueError, 'launch') as err:
            execution.run_check(self.repo, [str(self.repo / MARKER)])
        self.assertNotIn(MARKER, str(err.exception))
        result = self.probe(f'print({MARKER!r})', reject=True)
        self.assertIn('JSON', result['error'])

    @unittest.skipUnless(os.name == 'posix', 'requires a POSIX executable fixture')
    def test_project_supplied_sandbox_is_rejected(self):
        path = self.repo / 'wrapper'
        path.write_text('#!/bin/sh\nexit 1\n')
        path.chmod(0o700)
        result = self.probe('pass', '--require-sandbox', '--sandbox-launcher', str(path), reject=True)
        self.assertIn('outside the project', result['error'])

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_unknown_stop_on_replay_blocks_old_proof_and_cleanup(self):
        (self.repo / 'item').unlink()
        init(self.repo)
        worker = Path(isolation.prepare(self.repo, 'writer', ['a'])['path'])
        write(worker, 'a', 'updated')
        check = [sys.executable, '-c', 'pass']
        isolation.integrate(self.repo, 'writer', check)
        new_head = write(self.repo, 'b', 'other')
        with patch('aim_quality.execution._stop', side_effect=OSError('host unavailable')):
            with self.assertRaisesRegex(ValueError, 'termination'):
                isolation.integrate(self.repo, 'writer', check)
        record = isolation._read(isolation._folder(self.repo, 'writer'))
        with self.assertRaisesRegex(ValueError, 'host'):
            isolation.verify_result(self.repo, record)
        with self.assertRaisesRegex(ValueError, 'host'):
            isolation.cleanup(self.repo, 'writer')
        result = isolation.integrate(self.repo, 'writer', check, stopped_probe=record['pendingProbe'])
        self.assertEqual(new_head, result['verifiedHead'])
