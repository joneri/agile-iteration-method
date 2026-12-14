"""Small, read-only engineering observations for a real project or an empty repository."""
import json
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aim_installer.seed import project_roles_seed, shared_profile_seed
from aim_quality.localities import check_localities
from aim_quality import learning
from aim_quality.files import fingerprint


class FocusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        self.registry = self.repo / "absent" / "registry.sqlite3"

    def run_focus(self, *args, package=True, code=0):
        base = ROOT / "skills/agile-iteration-method" if package else ROOT
        result = subprocess.run(
            [sys.executable, "-B", "-S", str(base / "scripts/aim_engineering.py"),
             "--repo", str(self.repo), "focus", *args],
            cwd=self.repo, capture_output=True, text=True, timeout=8,
            env=dict(os.environ, AIM_LEARNING_REGISTRY=str(self.registry)),
        )
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return json.loads(result.stdout)

    def test_existing_singular_paths_have_real_references(self):
        report = check_localities(ROOT, ["engineering-checks"])
        self.assertTrue(report["valid"], report["diagnostics"])
        self.assertIn("scripts/aim_quality", [r["path"].rstrip("/") for r in report["localities"][0]["references"]])

    def test_board_checks_are_scoped_to_the_real_product_journey(self):
        self.repo = ROOT
        ui = self.run_focus("--file", "scripts/verify_aim_story_board.py")
        self.assertIn("tests/test_aim_ui_product.py", ui["tests"])
        self.assertIn("docs/ui-verification", ui["rules"])
        self.assertEqual(len(ui["projectSkills"]), 1)
        other = self.run_focus("--file", "scripts/aim_quality/focus.py")
        self.assertFalse(other["projectSkills"])
        self.assertIn("tests/test_aim_focus.py", other["tests"])

    def project(self):
        for folder in ("billing", "billing/tax", "shared", "tests"):
            (self.repo / folder).mkdir()
        for name in ("billing/tax/rate.py", "tests/billing.py", "tests/tax.py", "tests/shared.py"):
            (self.repo / name).write_text("pass")
        profile = shared_profile_seed().replace("    localities: []", """    localities:
      - id: invoices
        path: billing/
        tests:
          - tests/billing.py
        dependsOn:
          - shared
      - id: tax
        paths:
          - billing/tax
        tests:
          - tests/tax.py
      - id: shared
        path: shared
        tests:
          - tests/shared.py
        dependsOn:
          - invoices
      - id: unrelated
        path: bill
        tests:
          - tests/missing.py""").replace("    riskZones: []", """    riskZones:
      - id: tax-rules
        path: billing/tax
        reason: Verify rounding
      - id: unrelated
        path: bill
        reason: Ignore""")
        (self.repo / "aim.profile.yaml").write_text(profile)
        roles = project_roles_seed(self.repo)
        for role in ("dev", "reviewer"):
            roles = roles.replace(f"    {role}:\n      skills:", f"""    {role}:
      skills:
        - id: billing-check
          source: project
          path: policy.md
          status: available""")
        (self.repo / "aim.roles.yaml").write_text(roles)
        (self.repo / "policy.md").write_text("Never echo this file or run it.")

    def test_focus_selects_nested_paths_tests_and_dependencies_without_sibling_noise(self):
        self.project()
        expected = self.run_focus("--file", "billing/tax/rate.py", package=False)
        actual = self.run_focus("--file", "billing/tax/rate.py")
        self.assertEqual(actual, expected)
        self.assertTrue(actual["advisoryOnly"])
        self.assertEqual(actual["localities"], ["invoices", "tax", "shared"])
        self.assertCountEqual(actual["tests"], ["tests/billing.py", "tests/tax.py", "tests/shared.py"])
        self.assertEqual(actual["risks"], ["tax-rules"])
        self.assertEqual(actual["projectSkills"], [{"id": "billing-check", "path": "policy.md"}])
        self.assertNotIn("Never echo", str(actual))
        self.assertNotIn("unrelated", str(actual))
        self.assertFalse(actual["warnings"])
        self.assertEqual(self.run_focus("--file", "tests/tax.py")["localities"], ["tax"])
        self.assertEqual(self.run_focus("--file", "billing/new.py")["localities"], ["invoices", "shared"])
        self.assertEqual(self.run_focus("--file", "billings/unrelated.py")["localities"], [])
        self.assertEqual(self.run_focus("--file", "billing/[slug]/page.tsx")["localities"], ["invoices", "shared"])

    def test_empty_project_needs_no_setup_or_role_workflow(self):
        for phase, roles in [("planning", ["po", "tdo"]), ("implementation", ["dev"]),
                             ("review", ["reviewer"]), ("diagnosis", ["reviewer"])]:
            data = self.run_focus("--text", "browser keyboard interaction", "--phase", phase)
            self.assertEqual(data["capabilities"], ["web-interface"])
            self.assertEqual(list(data["checks"]), roles)
            self.assertTrue(all(30 < len(c) < 420 for c in data["checks"].values()))
            self.assertEqual(data["lessons"], [])
            self.assertEqual(data["projectSkills"], [])
            self.assertNotIn("Gate ", str(data))
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_scoped_project_skill_follows_the_declared_document_scope(self):
        self.project()
        profile = self.repo / "aim.profile.yaml"
        profile.write_text(profile.read_text().replace("    docs: []", """    docs:
      - id: tax-rounding
        path: policy.md
        loading: load_when_relevant
        appliesTo:
          - tax
        expectedUse: Check rounding
        recheckWhen:
          - Rates change"""))
        matched = self.run_focus("--file", "billing/tax/rate.py")
        self.assertEqual(matched["rules"], ["docs/tax-rounding"])
        self.assertEqual(matched["projectSkills"][0]["id"], "billing-check")
        other = self.run_focus("--file", "billing/new.py")
        self.assertFalse(other["rules"])
        self.assertFalse(other["projectSkills"])
        original = profile.read_text()
        for extra in ("repository", "missing-area"):
            profile.write_text(original.replace("          - tax\n        expectedUse:",
                                                f"          - tax\n          - {extra}\n        expectedUse:"))
            for path in ("billing/new.py", "billing/tax/rate.py"):
                invalid = self.run_focus("--file", path)
                self.assertFalse(invalid["rules"] or invalid["projectSkills"])
                self.assertTrue(invalid["warnings"])
        for loading in ("avoid_by_default", "stale_or_uncertain"):
            profile.write_text(original.replace("load_when_relevant", loading))
            blocked = self.run_focus("--file", "billing/tax/rate.py")
            self.assertFalse(blocked["rules"])
            self.assertFalse(blocked["projectSkills"])
        profile.write_text("invalid: profile")
        self.assertFalse(self.run_focus("--file", "billing/tax/rate.py")["projectSkills"])

    def test_installed_skill_uses_the_same_checks_with_windows_newlines(self):
        from aim_quality import focus
        path = self.repo / "references/role-skill-reviewer.md"
        path.parent.mkdir()
        source = (ROOT / "docs/workflow/role-skill-reviewer.md").read_text()
        path.write_bytes(source.replace("\n", "\r\n").encode())
        expected = focus._check("reviewer")
        with patch.object(focus, "BUNDLE_ROOT", self.repo):
            self.assertEqual(focus._check("reviewer"), expected)
            installed = self.repo / "docs/workflow/role-skill-reviewer.md"
            installed.parent.mkdir(parents=True)
            installed.write_text(source)
            path.write_text("## Shared check\n\nUnrelated repository content.")
            self.assertEqual(focus._check("reviewer"), expected)

    def test_local_recall_uses_specific_current_checks_without_guessing_from_incidental_words(self):
        (self.repo / "observed").write_text("private test evidence")
        evidence = fingerprint(self.repo, "observed")
        lesson = dict(title="Protect draft publication", context="Editor with autosave and shared selection",
                      problem="Publication can hide a lost write", action="Add a distinct reader",
                      check="Read the first version before publication", terms=["lost write"],
                      topics=["autosave"], phases=["review"], technologies=["python"])
        with patch.object(learning, "datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime.now(timezone.utc) - timedelta(days=93)
            learning.share(self.registry, self.repo, lesson, evidence)
        exact = self.run_focus("--text", "lost write", "--phase", "review")
        self.assertTrue(exact["lessons"][0]["olderThan90Days"])
        self.assertEqual(exact["lessons"][0]["check"], lesson["check"])
        self.assertNotIn("private test evidence", str(exact))
        for text in ("selection", "selection shared", "autosave publication unrelated query five words"):
            self.assertFalse(self.run_focus("--text", text, "--phase", "review")["lessons"])
        self.assertFalse(self.run_focus("--text", "lost write", "--phase", "planning")["lessons"])
        self.assertFalse(self.run_focus("--file", "lost/write.py")["lessons"])
        self.assertTrue(learning.recall(self.registry, "selection shared", "review")["lessons"])
        current = dict(lesson, context="Editor with autosave and shared replay")
        recent = learning.share(self.registry, self.repo, current, evidence)["record"]
        pick = self.run_focus("--text", "lost write", "--phase", "review")["lessons"][0]
        self.assertEqual(pick["id"], recent["id"])
        self.assertFalse(pick["olderThan90Days"])
        self.assertFalse(learning._focus_match({"title": "lost write"}, ["lost", "write"], "review"))

    def test_unsafe_or_obsolete_sources_cannot_be_recommended(self):
        self.project()
        (self.repo / "policy.md").unlink()
        (self.repo / "policy.md").symlink_to(self.repo / "aim.roles.yaml")
        (self.repo / "tests/tax.py").unlink()
        info = self.run_focus("--file", "billing/tax/rate.py")
        self.assertTrue(info["warnings"])
        self.assertEqual(info["projectSkills"], [])
        self.assertNotIn("tests/tax.py", info["tests"])
        self.assertIn("tests/billing.py", info["tests"])
        (self.repo / "aim.profile.yaml").write_text("bad: profile")
        data = self.run_focus("--file", "billing/tax/rate.py")
        self.assertTrue(data["warnings"])
        self.assertFalse(data["tests"])
        for bad in ("../outside", "/absolute", "billing/**", ""):
            with self.subTest(path=bad):
                self.assertIn("error", self.run_focus("--file", bad, code=2))
