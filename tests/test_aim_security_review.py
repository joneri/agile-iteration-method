import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts/aim_security_review.py"


class SecurityReviewTests(unittest.TestCase):
    def cli(self, action="check", ok=True):
        run = subprocess.run([sys.executable, "-I", "-B", TOOL, action, "--repo", self.repo],
                             text=True, capture_output=True)
        self.assertEqual(run.returncode, 0 if ok else 1, run.stderr)
        return run.stdout.strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        (self.repo / "VERSION").write_text("1.0.0")
        self.review = self.repo / "docs/security/release-review.json"
        self.review.parent.mkdir(parents=True)
        self.inventory = self.review.with_name("findings.json")
        self.inventory.write_text(json.dumps({"Socket": ["one"], "Snyk": []}))
        self.file = self.repo / "scripts/demo.py"
        self.file.parent.mkdir()
        self.file.write_text("pass")
        self.today = datetime.date.today()
        self.decision = dict(status="mitigated", rationale="Synthetic mitigation",
                             residualRisk="Synthetic limitation", evidence="scripts/demo.py")
        self.record = dict(version="1.0.0", reviewedOn=str(self.today), reviewer="Test reviewer",
                           sourceSha256=self.cli("fingerprint"), decisions={"Socket/one": self.decision})

    def save(self, ok=True):
        self.review.write_text(json.dumps(self.record))
        self.cli(ok=ok)

    def test_missing_stale_or_changed(self):
        self.cli(ok=False)
        self.save()
        self.record["version"] = "1.0.1"
        self.save(False)
        self.record["version"] = "1.0.0"
        self.file.write_text("changed")
        self.cli(ok=False)

    def test_new_untriaged_finding_and_unsupported_disposition(self):
        self.decision["status"] = "pending"
        self.save(False)
        self.decision["status"] = "mitigated"
        self.inventory.write_text(json.dumps({"Socket": ["one"], "Snyk": ["two"]}))
        self.record["sourceSha256"] = self.cli("fingerprint")
        self.save(False)

    def test_exception_requires_owner_expiry_and_justification(self):
        self.decision.update(status="exception")
        self.save(False)
        self.decision.update(owner="Maintainer", expiresOn=str(self.today))
        self.save(False)
        self.decision["expiresOn"] = str(self.today + datetime.timedelta(days=1))
        self.save()
        self.decision["rationale"] = " "
        self.save(False)

    def test_unbound_evidence_and_duplicate_keys_rejected(self):
        (self.repo / "unreviewed.txt").write_text("external")
        self.decision["evidence"] = "unreviewed.txt"
        self.save(False)
        self.inventory.write_text('{"Socket":[],"Socket":["one"],"Snyk":[]}')
        self.record["sourceSha256"] = self.cli("fingerprint")
        self.decision["evidence"] = "scripts/demo.py"
        self.save(False)
