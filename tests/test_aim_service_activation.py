"""Public entry and real Native dispatch must engage the same bounded checks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aim_installer.seed import project_roles_seed, shared_profile_seed
from aim_installer.yaml_lite import loads
from aim_quality.profiles import check_profiles
from aim_quality.focus import focus
from aim_quality.localities import check_localities
from aim_stories import dispatch_check
import test_aim_dispatch_preflight as native


def example(root):
    (root / "app.py").write_text("pass")
    (root / "test_app.py").write_text("pass")
    (root / "review.md").write_text("Review the actual recipient.")
    profile = shared_profile_seed().replace("    localities: []", """    localities:
      - id: store
        paths: ["app.py"]
        tests: ["test_app.py"]""").replace("    riskZones: []", """    riskZones:
      - id: writes
        paths: ["app.py"]""")
    (root / "aim.profile.yaml").write_text(profile)
    roles = project_roles_seed(root).replace("    reviewer:\n      skills:", """    reviewer:
      skills:
        - id: recipient
          path: review.md
          source: project
          status: available""")
    (root / "aim.roles.yaml").write_text(roles)


class ServiceActivationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def route(self, *args):
        tool = ROOT / "skills/agile-iteration-method/scripts/aim_route.py"
        proc = subprocess.run([sys.executable, "-B", "-S", str(tool), "--repo", ".", *args],
                              cwd=self.root, capture_output=True, text=True, timeout=10,
                              env={"AIM_LEARNING_REGISTRY": str(self.root / "no-registry")})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_project_profile_in_common_yaml_serializations(self):
        example(self.root)
        self.assertTrue(check_profiles(self.root)["valid"])
        self.assertEqual(loads("summary: Check the\n  real case\n  before dispatch"),
                         {"summary": "Check the real case before dispatch"})
        self.assertEqual(loads("summary: 'Check the case:\n  real data'"), {"summary": "Check the case: real data"})
        with self.assertRaises(ValueError):
            loads("title: actual\n  key: broken")
        self.assertEqual(loads("---\na:\n- b: value\n  c: [\"one, two\", \"three\"]\nd: 4\n...\n"),
                         {"a": [{"b": "value", "c": ["one, two", "three"]}], "d": 4})
        # Unsupported shapes must never silently become empty or flattened lists.
        for value in ('["../escape"]', '["src", ["nested"]]', '["a", null]'):
            p = self.root / "aim.profile.yaml"
            example(self.root)
            p.write_text(p.read_text().replace('["app.py"]', value))
            result = focus(self.root, ["app.py"], "", "planning")
            self.assertFalse(result["localities"])
            self.assertFalse(result["tests"])

    def test_starts_use_actual_checks_and_stay_read_only(self):
        for args in ([], ["--managed"]):
            expected = ["po", "tdo"] if args else ["po", "tdo", "dev", "reviewer"]
            self.assertEqual(list(self.route(*args)["advice"]["checks"]), expected)
            checks = self.route(*args, "--file", "index.html")["advice"]["checks"]
            self.assertIn("coldStart", checks["tdo"])
            self.assertIn("first use", checks["po"])
            if not args:
                self.assertIn("cold-start", checks["reviewer"])
        self.assertFalse(list(self.root.iterdir()))
        example(self.root)
        for args in ([], ["--managed"]):
            before = {p.name: p.read_bytes() for p in self.root.iterdir()}
            selected = self.route(*args, "--file", "app.py", "--text", "browser stale result")["advice"]
            self.assertEqual(selected["tests"], ["test_app.py"])
            self.assertEqual(selected["risks"], ["writes"])
            self.assertEqual(selected["capabilities"], ["web-interface"])
            self.assertEqual(selected["projectSkills"][0]["id"], "recipient")
            self.assertTrue(selected["advisoryOnly"])
            self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_unscoped_profiles_explain_gaps_without_claiming_coverage(self):
        example(self.root)
        p = self.root / "aim.profile.yaml"
        p.write_text(p.read_text().replace('        paths: ["app.py"]\n        tests: ["test_app.py"]',
                                           '        summary: local files'))
        result = self.route("--file", "app.py")["advice"]
        self.assertTrue(result["warnings"])
        self.assertFalse(result["localities"])
        self.assertFalse(result["tests"])

    def test_find_native_test_entry_without_ever_copying_a_command(self):
        manifest = self.root / "package.json"
        manifest.write_text(json.dumps({"scripts": {"test": "touch injected"}}))
        (self.root / "tests").mkdir()
        (self.root / "test").symlink_to("tests", target_is_directory=True)
        for args in ([], ["--managed"]):
            for selection in ([], ["--file", "public/app.js"]):
                advice = self.route(*args, *selection)["advice"]
                self.assertEqual(advice["testHints"], ["tests/", "package.json#scripts.test"])
                self.assertFalse(advice.get("tests"))
                self.assertNotIn("injected", str(advice))
        self.assertFalse((self.root / "injected").exists())
        manifest.write_text('{"scripts":[]}')
        self.assertEqual(self.route()["advice"]["testHints"], ["tests/"])
        example(self.root)
        self.assertFalse(self.route("--file", "app.py")["advice"].get("testHints"))

    def test_bare_start_and_assigned_directory_respect_phase_and_nested_paths(self):
        example(self.root)
        p = self.root / "aim.profile.yaml"
        (self.root / "src").mkdir()
        (self.root / "app.py").rename(self.root / "src/app.py")
        p.write_text(p.read_text().replace('["app.py"]', '["src/app.py"]'))
        for flags in ([], ["--managed"]):
            bare = self.route(*flags)["advice"]
            self.assertEqual([s["id"] for s in bare["projectSkills"]], ["recipient"])
            self.assertFalse(bare["localities"])
            nested = self.route(*flags, "--file", "src")["advice"]
            self.assertEqual(nested["tests"], ["test_app.py"])
            self.assertEqual(nested["risks"], ["writes"])
        self.assertFalse(focus(self.root, ["src"], "", "implementation")["projectSkills"])
        self.assertTrue(focus(self.root, ["src"], "", "review")["projectSkills"])

    def test_isolate_valid_localities_from_unrelated_runtime_references(self):
        example(self.root)
        p = self.root / "aim.profile.yaml"
        original = p.read_text()
        p.write_text(original.replace("    workingStateLocation:", "    runtimeLocation: .aim/\n    workingStateLocation:"))
        self.assertFalse(check_profiles(self.root, "repo")["valid"])
        result = check_localities(self.root)
        self.assertTrue(result["valid"])
        self.assertFalse(result["profileValid"])
        self.assertTrue(result["warnings"])
        advice = focus(self.root, ["app.py"], "", "planning")
        self.assertTrue(advice["warnings"])
        self.assertEqual(advice["tests"], ["test_app.py"])
        self.assertFalse(advice["risks"] or advice["projectSkills"] or advice["rules"])
        for invalid in [original.replace("app.py", ".aim/app.py"),
                        original.replace('profileVersion: "0.2"', 'profileVersion: "9"')]:
            p.write_text(invalid)
            self.assertFalse(check_localities(self.root)["valid"])
            self.assertFalse(focus(self.root, ["app.py"], "", "planning")["tests"])

    def test_native_dispatch_uses_frozen_path_and_role_no_project_knowledge_in_receipt(self):
        f = native.DispatchPreflightTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.native_plan()
        example(f.repo)
        path = f.repo / ".aim/product-backlog.json"
        before = path.read_bytes()
        with patch("aim_quality.learning.recall", side_effect=AssertionError("no implicit query")):
            response = f.check()
        self.assertEqual(response["advice"]["tests"], ["test_app.py"])
        self.assertEqual(list(response["advice"]["checks"]), ["dev"])
        self.assertIn("recipient", response["advice"]["checks"]["dev"])
        self.assertEqual(response["advice"]["projectSkills"], [])
        self.assertNotIn("advice", response["prospectiveAttempt"])
        self.assertEqual(path.read_bytes(), before)
        with patch("aim_quality.focus.delivery_advice", side_effect=AssertionError("no lookup before authorization")):
            with self.assertRaisesRegex(ValueError, "Stale"):
                dispatch_check(f.repo, f.start_request(), "a" * 64)
        self.assertNotIn("advice", self._unresolved(f.repo))

    def _unresolved(self, repo):
        self.root = repo
        return self.route("--file", "app.py")
