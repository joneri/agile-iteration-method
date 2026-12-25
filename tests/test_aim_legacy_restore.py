"""Recovery contracts on disposable projects. Never target a real AIM workspace."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import aim_legacy_cleanup as cleanup


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        self.files = {'.aim/state.json': b'{}', '.aim/increments/task.bin': b'\x00work',
                      '.aim/decisions/old.txt': b'earlier'}
        for name, data in self.files.items():
            output = self.repo / name
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)

    def cli(self, *args, ok=True):
        run = subprocess.run([sys.executable, str(ROOT / 'scripts/aim_legacy_cleanup.py'),
                              '--repo', str(self.repo), *args], text=True, capture_output=True)
        self.assertEqual(run.returncode, 0 if ok else 1, run.stderr)
        return json.loads(run.stdout if ok else run.stderr)

    def test_round_trip_and_separate_consent(self):
        preview = self.cli('preview')
        token = preview['inventorySha256']
        self.assertEqual(preview.get('action'), 'archive')
        self.cli('apply', '--permanent', '--confirm', '--expected-sha256', token, ok=False)
        saved = self.cli('apply', '--confirm', '--expected-sha256', token)
        archive = saved['archiveSha256']
        for name in self.files:
            self.assertFalse((self.repo / name).exists())
        plan = self.cli('preview-restore', '--archive', archive)
        self.assertEqual(plan['restoreFiles'], sorted(self.files))
        args = ('restore', '--archive', archive, '--expected-sha256', plan['inventorySha256'])
        self.cli(*args, ok=False)
        self.cli(*args, '--confirm')
        for name, data in self.files.items():
            self.assertEqual((self.repo / name).read_bytes(), data)
        self.assertEqual(self.cli('preview-restore', '--archive', archive)['restoreFiles'], [])

    def test_confirmed_permanent_only(self):
        preview = self.cli('preview', '--permanent')
        self.assertEqual(preview['action'], 'permanent')
        args = ('apply', '--expected-sha256', preview['inventorySha256'], '--confirm')
        self.cli(*args, ok=False)
        self.assertNotIn('archiveSha256', self.cli(*args, '--permanent'))
        self.assertFalse((self.repo / '.aim/state.json').exists())

    def save(self):
        return cleanup.apply(self.repo, cleanup.preview(self.repo)['inventorySha256'],
                             confirm=True)['archiveSha256']

    def test_modified_payload_or_manifest_cannot_restore(self):
        key = self.save()
        folder = self.repo / cleanup.RECOVERY / key
        for name in ['0', 'manifest.json']:
            file = folder / name
            before = file.read_bytes()
            file.write_bytes(before + b' ')
            with self.assertRaises(ValueError):
                cleanup.preview_restore(self.repo, key)
            self.assertFalse((self.repo / '.aim/state.json').exists())
            file.write_bytes(before)

    def test_changed_destination_or_link_rejects_entire_plan(self):
        key = self.save()
        plan = cleanup.preview_restore(self.repo, key)
        target = self.repo / '.aim/state.json'
        target.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            cleanup.restore(self.repo, key, plan['inventorySha256'], confirm=True)
        self.assertEqual(target.read_bytes(), b'changed')
        self.assertFalse((self.repo / '.aim/decisions/old.txt').exists())
        target.unlink()
        (self.repo / '.aim/decisions').symlink_to(self.repo, target_is_directory=True)
        with self.assertRaises(ValueError):
            cleanup.restore(self.repo, key, plan['inventorySha256'], confirm=True)
        self.assertFalse((self.repo / 'old.txt').exists())

    def test_partial_restore_needs_new_preview(self):
        from unittest.mock import patch
        key = self.save()
        plan = cleanup.preview_restore(self.repo, key)
        write = cleanup._write_new

        def fail_second(repo, path, *args):
            if path.endswith('task.bin'):
                raise OSError('fixture failure')
            write(repo, path, *args)

        with patch.object(cleanup, '_write_new', fail_second):
            result = cleanup.restore(self.repo, key, plan['inventorySha256'], confirm=True)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['restoredFiles'], ['.aim/decisions/old.txt'])
        with self.assertRaisesRegex(ValueError, 'inventory changed'):
            cleanup.restore(self.repo, key, plan['inventorySha256'], confirm=True)
        updated = cleanup.preview_restore(self.repo, key)
        cleanup.restore(self.repo, key, updated['inventorySha256'], confirm=True)
        for name, data in self.files.items():
            self.assertEqual((self.repo / name).read_bytes(), data)

    def test_failed_archive_write_never_deletes_originals(self):
        from unittest.mock import patch
        with patch.object(cleanup, '_write_new', side_effect=OSError('archive unavailable')):
            with self.assertRaises(OSError):
                self.save()
        for name, data in self.files.items():
            self.assertEqual((self.repo / name).read_bytes(), data)

    def test_current_observation_retains_referenced_legacy_data(self):
        import test_aim_observations as observations
        case = observations.ObservationTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        source = case.fixture.artifact('decisions/retained.md', 'Owner evidence')
        case.entry['sources'] = [source]
        observations.import_entry(case.repo, case.request)
        (case.repo / '.aim/epic.md').write_text('older work')
        preview = cleanup.preview(case.repo)
        self.assertIn(source['path'], preview['retainedCurrentRefs'])
        cleanup.apply(case.repo, preview['inventorySha256'], confirm=True)
        self.assertEqual((case.repo / source['path']).read_text(), 'Owner evidence')

    def test_change_during_archiving_stops_removal_even_with_same_timestamp(self):
        import os
        from unittest.mock import patch
        save = cleanup._save_archive
        file = self.repo / '.aim/decisions/old.txt'

        def changed(repo, preview):
            key = save(repo, preview)
            before = file.stat()
            file.write_bytes(b'changed')
            os.utime(file, ns=(before.st_atime_ns, before.st_mtime_ns))
            return key

        with patch.object(cleanup, '_save_archive', changed):
            report = cleanup.apply(self.repo, cleanup.preview(self.repo)['inventorySha256'], confirm=True)
        self.assertEqual(report['status'], 'partial')
        self.assertEqual(report['removedFileCount'], 0)
        self.assertEqual(file.read_bytes(), b'changed')
