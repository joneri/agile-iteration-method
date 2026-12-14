"""One blind first-use check for a Direct edit and a frozen Native journey."""
from pathlib import Path
import copy
import json
import subprocess
import sys
import tempfile
import unittest

import test_aim_stories as fixture
import aim_stories as stories

ROOT = fixture.ROOT
ENTRY = "QC-JOURNEY"
AUTHOR = {"id": "developer", "session": "writer"}


def website_trials():
    previous = ROOT / "tests/fixtures/first_use/aim-5.0.0.json"
    current = ROOT / "github-pages/assets/aim-guidance-review.json"
    return json.loads(previous.read_text())["coldStart"], json.loads(current.read_text())["firstUse"]["coldStart"]


def observation(**changes):
    return dict({
        "entry": ENTRY, "observer": {"id": "visitor", "session": "clean"},
        "isolated": True, "firstAction": "Open the provided account and choose Export",
        "observed": "Both seeded invoices opened in the spreadsheet and totalled 300.",
        "missing": [], "completed": True,
    }, **changes)


class ColdStartTests(unittest.TestCase):
    def test_blind_brief_does_not_read_project_or_disclose_the_answer(self):
        tool = ROOT / "skills/agile-iteration-method/scripts/aim_engineering.py"
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "private.txt").write_text("Hidden confirmation number: 43527")
            raw = subprocess.check_output([sys.executable, "-B", "-S", str(tool), "cold-start"],
                                          cwd=folder, text=True)
            self.assertEqual(list(json.loads(raw)), ["brief"])
            self.assertNotIn("43527", raw)
            self.assertNotIn("puzzle", raw)
            self.assertNotIn("invoice", raw)
            self.assertNotIn("to-do", raw)

    def test_real_first_requests_via_installed_direct_helper(self):
        original, revised = website_trials()
        self.assertEqual(self.assess(original, 1)["status"], "gap")
        self.assertEqual(self.assess(revised, 0)["status"], "met")

    def assess(self, witness, code, entry=ENTRY):
        with tempfile.TemporaryDirectory() as folder:
            tool = ROOT / "skills/agile-iteration-method/scripts/aim_engineering.py"
            data = dict(entry=entry, implementers=[AUTHOR], coldStart=witness)
            Path(folder, "trial.json").write_text(json.dumps(data))
            result = subprocess.run([sys.executable, "-B", "-S", str(tool), "cold-start",
                                     "--record", "trial.json"], cwd=folder, capture_output=True, text=True)
            self.assertEqual(result.returncode, code, result.stderr + result.stdout)
            return json.loads(result.stdout)

    def test_blank_account_and_explicit_sample_data_are_different(self):
        for resource in ("Last month's invoices", "CSV input", "A project with a saved task"):
            # Even a successful invented substitute cannot establish the promise.
            result = self.assess(observation(missing=[resource], observed="Made up a sample"), 1)
            self.assertEqual(result["status"], "gap")
            self.assertIn(resource, str(result["diagnostics"]))
        self.assertEqual(self.assess(observation(), 0)["status"], "met")

    def test_contaminated_incomplete_or_wrong_journey_cannot_pass(self):
        for changes in (dict(observer=None), dict(isolated=False), dict(completed=False),
                        dict(observer=dict(AUTHOR, id="visitor")), dict(observer=dict(AUTHOR, session="other")),
                        dict(entry="other")):
            with self.subTest(**changes):
                self.assertEqual(self.assess(observation(**changes), 1)["status"], "unproven")

    def test_report_shape_is_checked(self):
        for changes in (dict(completed=1), dict(missing=""), dict(observed=" "), dict(firstAction="")):
            with self.subTest(**changes):
                from aim_quality.review import assess_cold_start
                with self.assertRaises(ValueError):
                    assess_cold_start(ENTRY, [AUTHOR], observation(**changes))


class NativeColdStartTests(unittest.TestCase):
    review_options = {"coldStart": ENTRY}
    artifact = fixture.StoryDeliveryTests.artifact
    authority = fixture.StoryDeliveryTests.authority
    criterion_evidence = fixture.StoryDeliveryTests.criterion_evidence

    mutate = fixture.StoryDeliveryTests.mutate
    plan = fixture.StoryDeliveryTests.plan
    approve = fixture.StoryDeliveryTests.approve

    def setUp(self):
        fixture.StoryDeliveryTests.setUp(self)
        self.approve()
        self.mutate("review", {"deliveryId": "DI-1", "sourcePaths": ["app.py"]})

    def review(self, status="met", **fields):
        request = dict(deliveryId="DI-1", reviewMode="independent", findings=[],
                       implementer=AUTHOR, reviewer=dict(id="reviewer", session="informed"),
                       outcomeAssessment=dict(status=status, summary="First-use assessment.", **fields))
        return stories.review_record(self.repo, request, self.token)

    def test_real_first_requests_block_and_clear_native_readiness(self):
        original, revised = website_trials()
        with self.assertRaisesRegex(ValueError, "coldStart gap.*older saved puzzle"):
            self.review(coldStart=original)
        failed = self.review(status="gap", coldStart=original)
        ref = self.artifact("failed-trial.json", json.dumps(failed))
        with self.assertRaisesRegex(stories.StoryError, "outcome remains gap"):
            stories.execute(self.repo, "validate", dict(deliveryId="DI-1", evidence=[ref]), self.token)
        passed = self.review(coldStart=revised)
        ref = self.artifact("successful-trial.json", json.dumps(passed))
        stories.execute(self.repo, "validate", dict(deliveryId="DI-1", evidence=[ref]), self.token)

    def test_missing_and_invented_context_block_green_native_review(self):
        for fields in ({}, dict(coldStart=observation(missing=["order"])),
                       dict(coldStart=observation(isolated=False))):
            with self.assertRaisesRegex(ValueError, "coldStart"):
                self.review(**fields)
        record = self.review(coldStart=observation())
        self.assertEqual(record["originalRequirements"]["coldStart"], ENTRY)
        altered = copy.deepcopy(record)
        del altered["outcomeAssessment"]["coldStart"]
        invalid = self.artifact("missing.json", json.dumps(altered))
        with self.assertRaisesRegex(stories.StoryError, "coldStart"):
            stories.execute(self.repo, "validate", dict(deliveryId="DI-1", evidence=[invalid]), self.token)
        valid = self.artifact("valid.json", json.dumps(record))
        stories.execute(self.repo, "validate", dict(deliveryId="DI-1", evidence=[valid]), self.token)
