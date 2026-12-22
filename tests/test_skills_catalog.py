"""The post-release catalog check must not treat a successful install as publication."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sync_skills_catalog as catalog


class SkillsCatalogTests(unittest.TestCase):
    def setUp(self):
        self.files = {"SKILL.md": "# AIM\n\n## Build or change software\nUse `/aim approvals`.",
                      "manifest.json": '{"productVersion":"5.2.0"}', "scripts/check.py": "current"}
        self.page = (b"<span>SKILL.md</span><div><h1>AIM</h1><h2>Build or change software</h2>"
                     b"<p>Use <code>/aim approvals</code>.</p></div>")

    def snapshot(self, **changes):
        return json.dumps({"files": [{"path": k, "contents": v}
                                     for k, v in {**self.files, **changes}.items()]}).encode()

    def synchronize(self, responses, publish=True):
        with patch.object(catalog, "read_url", side_effect=responses), \
             patch.object(catalog.time, "sleep"), \
             patch.object(catalog, "install_from_github") as install:
            ok = catalog.synchronize(self.files, publish=publish, attempts=3)
        return ok, install.call_count

    def test_current_release_and_repeat_runs_make_no_installs(self):
        self.assertEqual(self.synchronize([self.snapshot(), self.page]), (True, 0))

    def test_install_once_then_wait_for_both_public_surfaces(self):
        old = self.snapshot(**{"scripts/check.py": "older helper"})
        responses = [old, self.page, self.snapshot(), b"<h2>Old instructions</h2>",
                     self.snapshot(), self.page]
        self.assertEqual(self.synchronize(responses), (True, 1))

    def test_outdated_preview_is_visible_even_when_download_matches(self):
        old = self.page.replace(b"Use ", b"Never use ")
        self.assertEqual(self.synchronize([self.snapshot(), old] * 3), (False, 0))
        self.assertFalse(catalog.preview_matches(self.page.replace(b"/aim", b"aim"), self.files["SKILL.md"]))
        self.assertFalse(catalog.preview_matches(b"<script>" + self.page + b"</script>", self.files["SKILL.md"]))

    def test_show_more_text_is_part_of_the_presentation(self):
        intro = self.page.split(b"<p>")[0] + b"</div><button>Show more</button>"
        rest = "<p>Use <code>/aim approvals</code>.</p>"
        def frame(text):
            return ("<script>self.__next_f.push(" + json.dumps([1, text]) + ")</script>").encode()
        data = intro + frame(f'3c:T{len(rest):x},') + frame(rest) + frame('{"restHtml":"$3c"}')
        self.assertTrue(catalog.preview_matches(data, self.files["SKILL.md"]))
        self.assertFalse(catalog.preview_matches(data.replace(b"Use ", b"Old "), self.files["SKILL.md"]))

    def test_preview_outage_does_not_trigger_reinstallation(self):
        missing = HTTPError(catalog.PAGE, 404, "Not found", None, None)
        self.assertEqual(self.synchronize([self.snapshot(), missing, self.snapshot(), self.page]), (True, 0))

    def test_read_only_check_cannot_generate_an_install(self):
        self.assertEqual(self.synchronize([self.snapshot(extra="unexpected"), self.page] * 3,
                                          publish=False), (False, 0))

    def test_stale_catalog_fails_after_a_single_install(self):
        stale = self.snapshot(**{"manifest.json": '{"productVersion":"4.8.18"}'})
        self.assertEqual(self.synchronize([stale, self.page] * 3), (False, 1))

    def test_outage_never_triggers_an_install_loop(self):
        self.assertEqual(self.synchronize([TimeoutError(), TimeoutError(), TimeoutError()]), (False, 0))

    def test_isolated_install_uses_real_public_source_and_respects_privacy_settings(self):
        with patch.dict(os.environ, {"DO_NOT_TRACK": "1", "GITHUB_TOKEN": "unrelated", "CI": "true"}), \
             patch.object(catalog, "_run") as run, patch.object(catalog, "_validate_installed_package") as verify:
            catalog.install_from_github()
        command = run.call_args.args[0]
        self.assertIn("joneri/agile-iteration-method", command)
        self.assertNotIn("--global", command)
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["DO_NOT_TRACK"], "1")
        self.assertEqual(env["CI"], "true")
        self.assertNotIn("GITHUB_TOKEN", env)
        self.assertFalse(Path(env["HOME"]).exists())
        verify.assert_called_once()

    def test_workflow_follows_publication_and_separates_manual_checks(self):
        release = (ROOT / ".github/workflows/release.yml").read_text()
        job = release.split("\n  skills-catalog:", 1)[1]
        self.assertIn("needs: publish", job)
        self.assertIn("!contains(needs.publish.outputs.version, '-')", job)
        self.assertIn("uses: ./.github/workflows/skills-catalog.yml", job)
        check = (ROOT / ".github/workflows/skills-catalog.yml").read_text()
        self.assertIn("contents: read", check)
        self.assertIn("persist-credentials: false", check)
        self.assertIn("workflow_dispatch:", check)
        self.assertIn("github.event.repository.default_branch", check)
        self.assertIn("git diff --exit-code", check)
        self.assertIn("github.run_attempt", check)
        self.assertIn('if [[ "$CREATED_IN" == "$ATTEMPT" ]]', check)
        self.assertIn('created_in: ${{ needs.publish.outputs.created_in }}', job)
        self.assertIn('created_in=$GITHUB_RUN_ATTEMPT', release.split("gh release create", 1)[1])
        self.assertNotIn("contents: write", check)

    @unittest.skipUnless(shutil.which("bash"), "GitHub Actions uses bash")
    def test_only_the_attempt_creating_the_stable_release_can_install(self):
        workflow = (ROOT / ".github/workflows/skills-catalog.yml").read_text()
        step = textwrap.dedent(workflow.split("run: |\n", 1)[1])
        tag = "v" + (ROOT / "VERSION").read_text().strip()
        # Simulate only the tag comparison and catalog invocation. Never
        # send an installation event from a workflow regression test.
        stubs = 'git() { return "$DIFF_STATUS"; }\npython3() { echo "invoked $*"; }\n'
        for release, created, attempt, diff, outcome in (
            (tag, "1", "1", 0, "install"),
            (tag, "2", "2", 0, "install"),
            (tag, "1", "2", 0, "read"),
            (tag, "", "1", 0, "read"),
            ("", "", "1", 0, "read"),
            ("v0.0.1", "1", "1", 0, "skip"),
            (tag, "1", "1", 1, "block"),
        ):
            with self.subTest(release=release, created=created, attempt=attempt, diff=diff):
                env = dict(os.environ, RELEASE_TAG=release, CREATED_IN=created,
                           ATTEMPT=attempt, DIFF_STATUS=str(diff))
                result = subprocess.run(["bash", "-c", stubs + step], cwd=ROOT, env=env,
                                        text=True, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, int(outcome == "block"), result.stderr)
                self.assertEqual("invoked " in result.stdout, outcome in {"install", "read"})
                self.assertEqual("--publish" in result.stdout, outcome == "install")
