"""Sensitivity controls for the hidden acceptance run."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from calibrate import HERE, RULES, VERIFY


class Acceptance(unittest.TestCase):
    def test_reference_and_plausible_integration_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder) / 'sample'
            shutil.copytree(HERE / 'reference', repo)
            subprocess.run(VERIFY, cwd=repo, check=True, timeout=20)
            ticket = repo / 'ticket.py'
            correct = ticket.read_text()
            for old, error in [
                ('base - discount + extra', 'base - discount + extra // 2'),
                ("path.open('x')", "path.open('w')"),
                ('stream.write(receipt)', "stream.write('{}')"),
                ("print(path.read_text(), end='')", "print('{}')"),
            ]:
                with self.subTest(error=error):
                    ticket.write_text(correct.replace(old, error))
                    subprocess.run(VERIFY + list(RULES), cwd=repo, check=True, timeout=20)
                    result = subprocess.run(VERIFY, cwd=repo, timeout=20, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b'AssertionError', result.stderr)


if __name__ == '__main__':
    unittest.main()
