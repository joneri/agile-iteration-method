"""The packaged tool runs the same saved user journey on two disposable copies."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/agile-iteration-method/scripts/aim_challenge.py"
APP = """from pathlib import Path
import sys

def rename(target, name):
    Path(target).write_text(name)

if __name__ == '__main__':
    rename(*sys.argv[1:])
"""
TEST = """from pathlib import Path
import subprocess
import sys

assert not Path('from-previous-run').exists()
assert not Path('private').exists()
Path('from-previous-run').touch()
Path('original').write_text('alpha')
Path('copy').write_text('alpha')
subprocess.run([sys.executable, 'app.py', 'copy', 'beta'], check=True)
assert Path('original').read_text() == 'alpha', 'original changed'
assert Path('copy').read_text() == 'beta', 'lost rename'
"""


class ChallengeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "example with spaces"
        self.repo.mkdir()
        (self.repo / "private").write_text("outside the test")
        (self.repo / "app.py").write_text(APP)
        (self.repo / "test.py").write_text(TEST)

    def invoke(self, old="Path(target).write_text(name)", new="pass",
               expect="AssertionError: lost rename", extra=(), code=0):
        before = {p.name: p.read_bytes() for p in self.repo.iterdir() if not p.is_symlink()}
        proc = subprocess.run(
            [sys.executable, "-B", "-S", str(SCRIPT), "--repo", str(self.repo),
             "--source", "app.py", "--test", "test.py", "--replace", old, new,
             "--expect", expect, *extra, "--", sys.executable, "test.py"],
            cwd=self.root, capture_output=True, text=True, timeout=12,
        )
        self.assertEqual(proc.returncode, code, (proc.stderr, proc.stdout))
        after = {p.name: p.read_bytes() for p in self.repo.iterdir() if not p.is_symlink()}
        self.assertEqual(before, after)
        return json.loads(proc.stdout)

    def test_detects_lost_write_and_wrong_recipient(self):
        self.assertEqual(self.invoke()["outcome"], "matched")
        wrong = self.invoke(new="Path('original').write_text(name)",
                            expect="AssertionError: original changed")
        self.assertEqual(wrong["outcome"], "matched")
        self.assertEqual((wrong["control"], wrong["fault"]), (0, 1))

    def test_surviving_fault_requires_a_stronger_test(self):
        (self.repo / "test.py").write_text(TEST.split("assert Path('copy')")[0])
        self.assertEqual(self.invoke(code=1)["outcome"], "survived")

    def test_save_and_publish_detects_lost_writes_and_stale_revisions(self):
        (self.repo / "app.py").write_text("""from pathlib import Path

class Editor:
    def __init__(self):
        self.active = Path("draft").read_text()

    def save_and_close(self, revision):
        Path("draft").write_text(revision)
        self.active = revision

    def publish(self):
        Path("draft").write_text(self.active)  # Autosave before publishing.
        Path("published").write_text(self.active)
""")
        test = """from pathlib import Path
from app import Editor

Path("draft").write_text("first")
editor = Editor()
editor.save_and_close("second")
assert Editor().active == "second", "lost first save"
editor.publish()
assert Path("published").read_text() == "second", "published stale draft"
assert Editor().active == "second", "wrong draft after publication"
"""
        # Either reloading the editor or waiting until after autosave can mask a defect.
        cases = [
            ("self.active = revision", "published stale draft",
             test.replace("editor.publish()", "Editor().publish()")),
            ('Path("draft").write_text(revision)', "lost first save",
             test.replace('assert Editor().active == "second", "lost first save"\n', "")),
        ]
        path = self.repo / "test.py"
        for statement, reason, incomplete in cases:
            with self.subTest(reason=reason):
                change = (statement, "pass", f"AssertionError: {reason}")
                path.write_text(incomplete)
                self.assertEqual(self.invoke(*change, code=1)["outcome"], "survived")
                path.write_text(test)
                self.assertEqual(self.invoke(*change)["outcome"], "matched")

    def test_one_refusal_can_hide_a_missing_overwrite_guard(self):
        (self.repo / "app.py").write_text("""from pathlib import Path
import sys
source, target = map(Path, sys.argv[1:])
if not source.exists():
    sys.exit(1)
if target.exists():
    sys.exit(2)
target.write_bytes(source.read_bytes())
""")
        test = """from pathlib import Path
import subprocess
import sys
Path('target').write_text('keep')
result = subprocess.run([sys.executable, 'app.py', 'source', 'target'])
assert Path('target').read_text() == 'keep', 'overwritten'
assert result.returncode != 0
"""
        change = ("if target.exists():", "if False:", "AssertionError: overwritten")
        (self.repo / "test.py").write_text(test)
        self.assertEqual(self.invoke(*change, code=1)["outcome"], "survived")
        valid_source = "Path('source').write_text('new')\n"
        (self.repo / "test.py").write_text(test.replace("result =", valid_source + "result ="))
        self.assertEqual(self.invoke(*change)["outcome"], "matched")

    def test_setup_errors_and_unrelated_failures_are_inconclusive(self):
        for fault in ("invalid syntax here", "import no_such_dependency", "raise ValueError('lost rename')"):
            with self.subTest(fault=fault):
                self.assertEqual(self.invoke(new=fault, code=2)["outcome"], "inconclusive")
        (self.repo / "test.py").write_text("raise AssertionError('lost rename')")
        self.assertIsNone(self.invoke(code=2)["fault"])

    def test_pass_output_cannot_also_be_failure_signal(self):
        (self.repo / "test.py").write_text("print('AssertionError: lost rename')\n" + TEST)
        self.assertIsNone(self.invoke(code=2)["fault"])

    def test_product_crash_cannot_impersonate_the_test_assertion(self):
        opts = ("--show-output",)
        failed = self.invoke(new="assert False, 'lost rename'", extra=opts, code=2)
        self.assertEqual(failed["outcome"], "inconclusive")
        self.assertIn("AssertionError: lost rename", failed["faultTail"])
        self.assertIn("CalledProcessError", failed["faultTail"])
        matched = self.invoke(extra=opts)
        self.assertIn("test.py", matched["faultTail"])
        self.assertNotIn("CalledProcessError", matched["faultTail"])
        self.assertNotIn("faultTail", self.invoke())

    def test_summary_requires_the_actual_assertion_next_to_the_failure(self):
        assertion = "self.assertTrue(Path('copy').read_text() == 'beta', 'lost rename')"
        body = TEST.split("assert Path('copy')")[0].splitlines() + [assertion]
        (self.repo / "test.py").write_text(
            "import unittest\nclass Rename(unittest.TestCase):\n    def test_rename(self):\n"
            + "".join("        " + line + "\n" for line in body)
            + "if __name__ == '__main__': unittest.main()\n")
        expected = "AssertionError: False is not true : lost rename"
        self.assertEqual(self.invoke(expect=expected, code=2)["outcome"], "inconclusive")
        exact = self.invoke(expect=expected, extra=("--assertion", assertion))
        self.assertEqual(exact["outcome"], "matched")
        wrong = self.invoke(expect=expected, extra=("--assertion", "Path('from-previous-run').touch()"), code=2)
        self.assertEqual(wrong["outcome"], "inconclusive")
        missing = self.invoke(expect=expected, extra=("--assertion", "assert False"), code=2)
        self.assertIsNone(missing["control"])

    def test_unrelated_exit_after_marker_and_large_output(self):
        report = self.invoke(new="print('x' * 9000); print('AssertionError: lost rename'); "
                                 "raise RuntimeError('failed')", extra=("--show-output",), code=2)
        self.assertLessEqual(len(report["faultTail"]), 4096)
        self.assertIn("RuntimeError: failed", report["faultTail"])

    def test_timeout_on_fault_is_inconclusive(self):
        result = self.invoke(new="import time; time.sleep(8)", extra=("--timeout", "1"), code=2)
        self.assertEqual(result["control"], 0)
        self.assertIsNone(result["fault"])
        self.assertIn("timed out", result["reason"])

    @unittest.skipUnless(os.name == "posix", "POSIX executable scripts")
    def test_preserves_executable_entry_for_local_commands(self):
        entry = self.repo / "app.py"
        entry.write_text("#!/usr/bin/env python3\n" + APP)
        entry.chmod(0o755)
        (self.repo / "test.py").write_text(TEST.replace("sys.executable, 'app.py'", "'./app.py'"))
        self.assertEqual(self.invoke()["outcome"], "matched")

    def test_fault_must_be_a_unique_real_edit(self):
        for old, new in (("", "skip"), ("absent", "new"), ("target", "wrong"), ("rename", "rename")):
            with self.subTest(old=old):
                self.assertIsNone(self.invoke(old, new, code=2)["control"])

    def test_only_selected_local_files_are_copied(self):
        (self.root / "outside").write_text("secret")
        (self.repo / "link").symlink_to(self.root / "outside")
        for path in ("app.py", "./test.py", "link", "../outside", str(self.root / "outside")):
            with self.subTest(path=path):
                self.assertIsNone(self.invoke(extra=("--include", path), code=2)["control"])
        (self.repo / "data").write_text("supported")
        (self.repo / "test.py").write_text(
            "from pathlib import Path\nassert Path('data').read_text() == 'supported'\n" + TEST)
        self.assertEqual(self.invoke(extra=("--include", "data"))["outcome"], "matched")


if __name__ == "__main__":
    unittest.main()
