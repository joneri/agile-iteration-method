"""Project reflection through the shipped commands, including tea-scene regressions."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProjectReflectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.registry = self.base / "shared.sqlite3"
        self.project = self.base / "game"
        self.other = self.base / "other" / "game"
        for root in (self.project, self.other):
            root.mkdir(parents=True)
        self.package = ROOT

    def run_entry(self, repo, *args, payload=None):
        run = subprocess.run(
            [sys.executable, "-B", "-S", str(self.package / "scripts/aim_engineering.py"),
             "--repo", str(repo), *args], cwd=self.other, text=True, capture_output=True,
            input=payload, env=dict(os.environ, AIM_LEARNING_REGISTRY=str(self.registry)),
            timeout=10)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return json.loads(run.stdout)

    def review(self, status, description, ident="F5", files=()):
        payload = json.dumps(dict(reviewMode="independent",
            sources=[dict(path=path, sha256="0"*64) for path in files], findings=[
            dict(id=ident, severity="material", status=status, description=description)])).encode()
        digest = hashlib.sha256(payload).hexdigest()
        path = f".aim/review-{digest}.json"
        (self.project / path).write_bytes(payload)
        return dict(path=path, sha256=digest)

    def test_kettle_history_and_automatic_followup_stay_local(self):
        aim = self.project / ".aim"
        aim.mkdir()
        first = self.review("open", "Kettle intersects sleeve despite passing finger tests.")
        final = self.review("resolved", "Mesh checks now cover kettle body, handle and sleeve.")
        ledger = aim / "product-backlog.json"
        ledger.write_text(json.dumps(dict(deliveries=[
            dict(id="DI-CUP", coreReviews=[dict(report=first)], reviewEvidence=[final])])))
        before = {p: p.read_bytes() for p in aim.iterdir()}
        for self.package in (ROOT, ROOT / "skills/agile-iteration-method"):
            with self.subTest(package=self.package):
                focus = self.run_entry(self.project, "focus", "--text", "kettle sleeve")
                self.assertIn("projectFinding", focus)
                self.assertEqual(focus["projectFinding"]["id"], "F5")
                self.assertNotIn("Mesh checks", json.dumps(focus))
                self.assertNotIn("projectFinding", self.run_entry(self.project, "focus", "--text", "kettle"))
                report = self.run_entry(self.project, "reflect", "--text", "kettle")
                self.assertEqual(report["project"], "game")
                self.assertEqual(len(report["findings"]), 1)
                item = report["findings"][0]
                self.assertEqual((item["delivery"], item["reviewMode"], item["status"]),
                                 ("DI-CUP", "independent", "resolved"))
                self.assertEqual(item["source"], final)
                self.assertEqual(item["previousOpen"], first)
                self.assertFalse(self.run_entry(self.other, "reflect")["findings"])
        self.assertEqual(before, {p: p.read_bytes() for p in aim.iterdir()})
        self.assertFalse(self.registry.exists())

    def test_original_symptom_is_searchable_when_resolution_omits_it(self):
        aim = self.project / ".aim"
        aim.mkdir()
        earlier = self.review("open", "Arm touches kettle sleeve.", "F5: arm")
        later = self.review("resolved", "Rechecked the animation.", "F5: arm")
        (aim / "product-backlog.json").write_text(json.dumps(dict(deliveries=[
            dict(id="DI-CUP", coreReviews=[dict(report=earlier)], reviewEvidence=[later])])))
        item = self.run_entry(self.project, "reflect", "--text", "kettle sleeve")["findings"][0]
        self.assertEqual(item["id"], "F5: arm")
        self.assertIn("kettle sleeve", item["previousDescription"])
        automatic = self.run_entry(self.project, "focus", "--text", "kettle sleeve")["projectFinding"]
        self.assertEqual(automatic["previousOpen"], earlier)
        self.assertNotIn("F5: arm", json.dumps(automatic))

    def test_rework_after_review_has_a_separate_local_source(self):
        aim = self.project / ".aim"
        aim.mkdir()
        prior = self.review("resolved", "Grip contact passed.")
        rework = {"from": "acceptance", "reason": "Owner reports floating scissors", "reviewEvidence": [prior]}
        (aim / "product-backlog.json").write_text(json.dumps(dict(deliveries=[
            dict(id="DI-CUP", reworkHistory=[rework])])))
        report = self.run_entry(self.project, "reflect")
        item = report["rework"][0]
        self.assertEqual(item["from"], "acceptance")
        self.assertEqual(item["priorReview"], prior)
        self.assertIn("floating scissors", item["reason"])
        focus = self.run_entry(self.project, "focus", "--text", "floating scissors")
        self.assertEqual(focus["projectFinding"]["reworkIndex"], 0)
        self.assertNotIn("floating scissors", json.dumps(focus))
        self.assertFalse(self.run_entry(self.other, "reflect")["rework"])

    def test_file_only_assignment_finds_prior_review_without_a_query(self):
        aim = self.project / ".aim"
        aim.mkdir()
        ref = self.review("open", "Kettle contacts sleeve", files=["tools/TeaCheck.hpp"])
        (aim / "product-backlog.json").write_text(json.dumps(dict(deliveries=[
            dict(id="DI-CUP", reviewEvidence=[ref])])))
        advice = self.run_entry(self.project, "focus", "--file", "tools/TeaCheck.hpp")
        self.assertTrue(advice["projectFinding"]["fileOverlapOnly"])
        self.assertEqual(advice["projectFinding"]["source"], ref)
        self.assertNotIn("projectFinding", self.run_entry(self.project, "focus", "--file", "TeaCheck.hpp"))
        self.assertNotIn("projectFinding", self.run_entry(
            self.project, "focus", "--file", "tools/TeaCheck.hpp", "--text", "audio timing"))

    def test_origin_filter_before_limit_and_no_shared_fallback(self):
        for index, repo in enumerate([self.project] + [self.other] * 5):
            proof = b"existing test"
            (repo / "test").write_bytes(proof)
            self.run_entry(repo, "learning", "share", "--evidence", "test",
                           "--evidence-sha256", hashlib.sha256(proof).hexdigest(),
                           payload=json.dumps(dict(title=f"Contact {index}", problem=f"Gap {index}",
                                                   context="Arm", action="Check sleeve", check="Mesh")))
        view = self.run_entry(self.project, "reflect")
        self.assertEqual([item["title"] for item in view["lessons"]], ["Contact 0"])
        self.assertFalse(self.run_entry(self.project, "reflect", "--text", "unrelated")["lessons"])
        self.assertNotIn(str(self.project), json.dumps(view))

    def test_tampered_and_unreferenced_reviews_do_not_surface(self):
        aim = self.project / ".aim"
        aim.mkdir()
        ref = self.review("open", "Kettle sleeve")
        self.review("open", "Unreferenced kettle sleeve")
        (aim / "product-backlog.json").write_text(json.dumps(dict(deliveries=[
            dict(id="DI-CUP", reviewEvidence=[ref])])))
        with (self.project / ref["path"]).open("ab") as stream:
            stream.write(b" ")
        report = self.run_entry(self.project, "reflect")
        self.assertTrue(report["warnings"])
        self.assertFalse(report["findings"])
        self.assertNotIn("projectFinding", self.run_entry(self.project, "focus", "--text", "kettle sleeve"))
