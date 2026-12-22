"""Real detached workers, concurrent target changes and recovery on the integrated tree."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aim_quality import isolation as iso


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def init(root):
    git(root, "init", "-q", "-b", "target")
    git(root, "config", "user.name", "Fixture")
    git(root, "config", "user.email", "fixture@example.invalid")
    (root / ".gitignore").write_text(".aim/\nignored\n")
    (root / "a").write_text("one")
    (root / "b").write_text("two")
    git(root, "add", ".")
    git(root, "commit", "-qm", "base")


def write(root, path, text):
    (root / path).write_text(text)
    git(root, "add", path)
    git(root, "commit", "-qm", path)
    return git(root, "rev-parse", "HEAD")


CHECK = [sys.executable, "-c", "assert open('a').read()=='new' and open('b').read()=='two'"]


@unittest.skipUnless(shutil.which("git"), "requires Git")
class Isolation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        init(self.repo)
        self.rec = iso.prepare(self.repo, "one", ["a"])
        self.worker = Path(self.rec["path"])
        self.tip = write(self.worker, "a", "new")

    def test_tested_candidate_idempotent_and_clean(self):
        self.assertEqual(iso.prepare(self.repo, 'one', ['a'])['path'], str(self.worker))
        write(self.repo, "extra", "other")
        r = iso.integrate(self.repo, 'one', CHECK)
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), r["commit"])
        self.assertEqual(iso.integrate(self.repo, 'one', CHECK)["commit"], r["commit"])
        self.assertEqual((self.repo / "extra").read_text(), "other")
        (self.worker / "ignored").write_text("mine")
        with self.assertRaises(ValueError):
            iso.cleanup(self.repo, 'one')
        self.assertTrue((self.worker / "ignored").exists())
        (self.worker / "ignored").unlink()
        iso.cleanup(self.repo, 'one')
        iso.cleanup(self.repo, 'one')
        self.assertFalse(self.worker.exists())

    def test_semantic_conflict_and_retry(self):
        head = write(self.repo, "b", "changed")
        with self.assertRaisesRegex(ValueError, "check"):
            iso.integrate(self.repo, 'one', CHECK)
        self.assertEqual(git(self.repo, 'rev-parse', 'HEAD'), head)
        self.assertEqual((self.repo / 'a').read_text(), 'one')
        self.assertEqual(git(self.worker, 'rev-parse', 'HEAD'), self.tip)
        write(self.repo, 'b', 'two')
        iso.integrate(self.repo, 'one', CHECK)

    def test_stale_target_and_different_branch(self):
        git(self.repo, 'switch', '-qc', 'other')
        with self.assertRaises(ValueError):
            iso.integrate(self.repo, 'one', CHECK)
        git(self.repo, 'switch', '-q', 'target')
        head = write(self.repo, 'a', 'user')
        with self.assertRaises(ValueError):
            iso.integrate(self.repo, 'one', CHECK)
        self.assertEqual(git(self.repo, 'rev-parse', 'HEAD'), head)
        self.assertEqual((self.repo / 'a').read_text(), 'user')

    def test_foreign_diff_and_dirty_work(self):
        (self.repo / 'a').write_text("user")
        with self.assertRaises(ValueError):
            iso.integrate(self.repo, 'one', CHECK)
        self.assertEqual((self.repo / 'a').read_text(), 'user')
        (self.repo / 'a').write_text("one")
        write(self.worker, 'b', 'foreign')
        with self.assertRaisesRegex(ValueError, 'scope'):
            iso.integrate(self.repo, 'one', CHECK)
        with self.assertRaises(ValueError):
            iso.cleanup(self.repo, 'one')
        self.assertTrue(self.worker.exists())

    def test_changed_target_during_check(self):
        changed = [sys.executable, '-c', f"open({str(self.repo/'b')!r}, 'w').write('mine')"]
        with self.assertRaises(ValueError):
            iso.integrate(self.repo, 'one', changed)
        self.assertEqual((self.repo/'b').read_text(), 'mine')
        self.assertEqual(git(self.repo,'rev-parse','HEAD'),self.rec['base'])

    def test_resume_after_ff_before_receipt(self):
        save = iso._save
        def crash(path, record):
            if record.get('commit'):
                raise InterruptedError('interrupted')
            save(path,record)
        with patch.object(iso, '_save', side_effect=crash), self.assertRaises(InterruptedError):
            iso.integrate(self.repo, 'one', CHECK)
        head = git(self.repo,'rev-parse','HEAD')
        self.assertNotEqual(head, self.rec['base'])
        self.assertEqual(iso.integrate(self.repo, 'one', CHECK)['commit'], head)

    def test_mutating_probe_retained(self):
        with self.assertRaises(ValueError):
            iso.integrate(self.repo, 'one', [sys.executable, '-c', "open('b','w').write('oops')"])
        self.assertIn('aim-',git(self.repo,'worktree','list'))
        self.assertEqual((self.repo/'b').read_text(),'two')

    def test_reverted_result_cannot_be_replayed(self):
        iso.integrate(self.repo, 'one', CHECK)
        write(self.repo, 'a', 'rolled back')
        with self.assertRaisesRegex(ValueError, 'changed'):
            iso.integrate(self.repo, 'one', CHECK)

    def test_hidden_local_edit_cannot_be_cleaned(self):
        iso.integrate(self.repo,'one',CHECK)
        git(self.worker,'update-index','--assume-unchanged','a')
        (self.worker/'a').write_text('local')
        with self.assertRaises(ValueError):
            iso.cleanup(self.repo,'one')
        self.assertEqual((self.worker/'a').read_text(),'local')

    def test_transient_out_of_scope_commit_is_not_imported(self):
        write(self.worker, 'b', 'foreign')
        write(self.worker, 'b', 'two')
        with self.assertRaisesRegex(ValueError, 'scope'):
            iso.integrate(self.repo,'one',CHECK)

    def test_cleanup_rechecks_actual_integration(self):
        result = iso.integrate(self.repo, 'one', CHECK)
        result['tip'] = write(self.worker, 'a', 'not merged')
        iso._save(self.worker.parent/'worker.json',result)
        with self.assertRaises(ValueError):
            iso.cleanup(self.repo,'one')
        self.assertEqual((self.worker/'a').read_text(),'not merged')

    def test_cleanup_rejects_worker_without_ownership_marker(self):
        iso.integrate(self.repo, 'one', CHECK)
        admin = Path(git(self.worker, 'rev-parse', '--absolute-git-dir'))
        (admin/'aim-worker').unlink()
        with self.assertRaises(ValueError):
            iso.cleanup(self.repo,'one')
        self.assertTrue(self.worker.exists())

    def test_unrelated_directory_name_is_not_a_worker(self):
        from aim_quality.workspaces import authoritative
        path = self.repo/'aim-workers'/'normal-project'
        path.mkdir(parents=True)
        authoritative(path)

    def test_replay_checks_the_new_combination(self):
        iso.integrate(self.repo, 'one', CHECK)
        write(self.repo,'b','new contract')
        with self.assertRaisesRegex(ValueError, 'check'):
            iso.integrate(self.repo,'one',CHECK)
        head = write(self.repo,'b','two')
        self.assertEqual(iso.integrate(self.repo,'one',CHECK)['verifiedHead'],head)

    def test_failed_checkout_without_worker_leaves_no_claim(self):
        with patch.object(iso, '_add', side_effect=OSError('no worktree support')):
            with self.assertRaises(OSError):
                iso.prepare(self.repo, 'unavailable', ['b'])
        self.assertFalse((iso._folder(self.repo,'unavailable')/'worker.json').exists())
        self.assertEqual(git(self.worker, 'rev-parse', 'HEAD'), self.tip)
