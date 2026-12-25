"""Release-publication contract tests."""

from __future__ import annotations

import hashlib
import json
import os
import textwrap
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from aim_test_source import copy_source_tree


REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from aim_publication import (  # noqa: E402
    PUBLIC_ADAPTIVE_SOURCE_COMMAND,
    PUBLIC_CAMPAIGN_IMAGE_PATH,
    PUBLIC_ORIGIN,
    PUBLIC_EVALUATION_PATH,
    PUBLIC_PRODUCT_CAPTURES,
    PUBLIC_PRESS_KIT_PATH,
    PUBLIC_PRESS_MEMBERS,
    PUBLIC_SITE_ASSETS,
    PUBLIC_SKILL_INSTALL_COMMAND,
    PublicationError,
    SCHEMA_RELATIVE_PATHS,
    build_artifact,
    expected_schema_id,
    validate_artifact,
    validate_source,
)


class PublicationContractTests(unittest.TestCase):
    def test_first_request_catches_the_launch_failure_even_with_fresh_fingerprints(self):
        from aim_guidance import GuidanceError, validate_first_request, REVIEW_PATH

        fixtures = REPO_ROOT / "tests/fixtures/first_use"
        original = (fixtures / "aim-5.0.0.html").read_text()
        blocked = json.loads((fixtures / "aim-5.0.0.json").read_text())
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            validate_artifact(output)
            page = output / "index.html"
            html = page.read_text()
            review = json.loads((output / REVIEW_PATH).read_text())
            trial = review["firstUse"]
            start = html.index('<p class="eyebrow">How it works')
            end = html.index('<div class="split" id="assurance">', start)
            page.write_text(html[:start] + original + html[end:])
            binding = next(item for item in review["pages"] if item["path"] == "index.html")
            binding["sha256"] = hashlib.sha256(page.read_bytes()).hexdigest()
            # First reuse a successful witness, then supply the real failed trial.
            for record, reason in [(trial, "clipboard"), (blocked, "gap.*older saved puzzle")]:
                review["firstUse"] = record
                (output / REVIEW_PATH).write_text(json.dumps(review))
                with self.assertRaisesRegex(PublicationError, reason):
                    validate_artifact(output)
        with self.assertRaisesRegex(GuidanceError, "stale"):
            validate_first_request(html.replace("empty project folder", "existing workspace"), trial)
        with self.assertRaisesRegex(GuidanceError, "clipboard"):
            validate_first_request(html, dict(trial, clipboard=blocked["clipboard"]))

    def test_launch_film_is_captioned_and_integral_in_both_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            page = (output / "index.html").read_text()
            self.assertLess(page.index("<video"), page.index('id="terminal-install"'))
            for name in ("aim-5.mp4", "aim-5-720p.mp4", "aim-5.en.vtt", "aim-5-poster.webp"):
                with self.subTest(asset=name):
                    asset = output / "github-pages/assets/film" / name
                    original = asset.read_bytes()
                    asset.write_bytes(original[:18])
                    with self.assertRaisesRegex(PublicationError, "film"):
                        validate_artifact(output)
                    asset.write_bytes(original)
            validate_artifact(output)

    def test_built_with_aim_shows_the_trailer_without_distributing_aimedit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            page = (output / "index.html").read_text()
            self.assertIn('href="#built-with-aim"', page)
            section = page.split('id="built-with-aim"', 1)[1].split("</section>", 1)[0]
            self.assertIn("Built with AIM", section)
            self.assertIn('controls playsinline preload="none"', section)
            self.assertIn('kind="captions" label="English" srclang="en"', section)
            self.assertNotIn("autoplay", section)
            self.assertNotRegex(page, r"""(?i)href=["'][^"']*aimedit""")
            media = {f"github-pages/assets/film/aimedit.{ext}" for ext in ("mp4", "jpg", "en.vtt")}
            self.assertEqual({p.relative_to(output).as_posix() for p in output.rglob("*")
                              if "aimedit" in p.name.lower()}, media)
            for path in media:
                self.assertIn(f'"{path}"', section)
                self.assertEqual((output / path).read_bytes(), (REPO_ROOT / path).read_bytes())

    def test_project_learning_film_ships_with_captions_and_description(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            page = (output / "index.html").read_text()
            section = page.split('id="project-learning"', 1)[1].split("</section>", 1)[0]
            self.assertIn('controls playsinline preload="none"', section)
            self.assertIn('kind="captions" label="English" srclang="en"', section)
            self.assertNotIn("autoplay", section)
            description = section.split("Read the film description", 1)[1].split("</details>", 1)[0]
            self.assertEqual(description.count("/aim reflect"), 1)
            dialogue = (
                "/aim reflect", "19:00", "18:00", "Fix it.", "19:00", "test",
                "next day", "Move it to the park.", "remembered", "Home", "park", "19:00",
            )
            for turn in dialogue:
                self.assertIn(turn, description)
                description = description.split(turn, 1)[1]
            self.assertIn("Lily", section)
            self.assertIn("28 seconds", section)
            self.assertIn('href="school.html#lesson-3"', section)
            for extension in ("mp4", "jpg", "en.vtt"):
                path = f"github-pages/assets/film/aim-reflect.{extension}"
                url = path if extension == "jpg" else path + "?v=2"
                self.assertIn(f'"{url}"', section)
                self.assertEqual((output / path).read_bytes(), (REPO_ROOT / path).read_bytes())

    def test_launch_film_requires_accessible_non_autoplay_playback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            page = copied / "index.html"
            original = page.read_text()
            for before, after in (('<video ', '<video autoplay '),
                                  ('kind="captions"', 'kind="metadata"'),
                                  ('src="github-pages/assets/film/aim-5.mp4"', 'src="old.mp4"')):
                with self.subTest(change=after):
                    self.assertIn(before, original)
                    page.write_text(original.replace(before, after))
                    with self.assertRaisesRegex(PublicationError, "film"):
                        validate_source(copied)

    def test_native_film_sources_keep_cut_05_first_and_never_bypass_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            page = copied / "index.html"
            original = page.read_text()
            master = '<source src="github-pages/assets/film/aim-5.mp4" type="video/mp4">'
            fallback = '<source src="github-pages/assets/film/aim-5-720p.mp4" type="video/mp4">'
            self.assertLess(original.index(master), original.index(fallback))
            for broken in (original.replace(fallback, ""),
                           original.replace(fallback, master),
                           original.replace("<video ", '<video src="only.mp4" '),
                           original.replace(master, "TEMP").replace(fallback, master).replace("TEMP", fallback)):
                page.write_text(broken)
                with self.assertRaisesRegex(PublicationError, "film"):
                    validate_source(copied)

    def test_school_is_shipped_with_working_local_destinations(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            self.assertTrue((output / "school.html").is_file())
            for relative in ("aim-school.css", "aim-school.js", "images/professor-aim.png"):
                self.assertTrue((output / "github-pages/assets" / relative).is_file())
            validate_artifact(output)

    def test_school_build_request_can_start_in_an_empty_folder(self) -> None:
        page = (REPO_ROOT / "school.html").read_text()
        request = page.split('<code id="school-build-intent">', 1)[1].split('</code>', 1)[0]
        self.assertTrue(request.startswith('/aim start "'))
        for requirement in ("birthday invitation", "name", "date", "time", "location",
                            "PNG", "resource limits", "open"):
            self.assertIn(requirement, request)
        self.assertNotRegex(request.lower(), r"we discussed|as above|previous lesson|puzzle")

    def test_school_release_drift_blocks_source_and_packaged_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            page = copied / "school.html"
            current = (copied / "VERSION").read_text().strip()
            page.write_text(page.read_text().replace(
                f'data-aim-version="{current}"', 'data-aim-version="0.0.0"'))
            with self.assertRaisesRegex(PublicationError, "review guidance"):
                validate_source(copied)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            page = output / "school.html"
            page.write_text(page.read_text().replace('data-aim-version="', 'data-aim-version="old-'))
            with self.assertRaisesRegex(PublicationError, "review guidance"):
                validate_artifact(output)

    def test_school_missing_assets_and_broken_navigation_block_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            image = copied / "github-pages/assets/images/professor-aim.png"
            image_bytes = image.read_bytes()
            image.unlink()
            with self.assertRaisesRegex(PublicationError, "missing local destination"):
                validate_source(copied)
            image.write_bytes(image_bytes)
            page = copied / "school.html"
            original = page.read_text()
            for replacement in ('href="#missing-lesson"', 'href="index.html#missing-section"'):
                page.write_text(original.replace('href="#lesson-1"', replacement, 1))
                with self.subTest(replacement=replacement):
                    with self.assertRaisesRegex(PublicationError, "broken section link"):
                        validate_source(copied)

    def test_stale_preview_references_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            path = copied / "index.html"
            original = path.read_text()
            current = PUBLIC_ORIGIN + "github-pages/assets/images/aim-5-preview.png"
            for marker in ('property="og:image"', 'name="twitter:image"'):
                with self.subTest(marker=marker):
                    path.write_text(original.replace(marker + ' content="' + current,
                                                     marker + ' content="' + PUBLIC_ORIGIN + 'AIM_OG.png'))
                    with self.assertRaisesRegex(PublicationError, "preview metadata"):
                        validate_source(copied)
            path.write_text(original.replace('"image": "' + current,
                                             '"image": "' + PUBLIC_ORIGIN + 'AIM_OG.png'))
            with self.assertRaisesRegex(PublicationError, "preview structured image"):
                validate_source(copied)

    def test_missing_preview_and_nonsquare_icon_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            preview = copied / "github-pages/assets/images/aim-5-preview.png"
            data = preview.read_bytes()
            preview.unlink()
            with self.assertRaisesRegex(PublicationError, "publication image is missing"):
                validate_source(copied)
            preview.write_bytes(data)
            (copied / "github-pages/assets/images/aim-icon.png").write_bytes(
                (copied / "AIM_OG.png").read_bytes())
            with self.assertRaisesRegex(PublicationError, "icon must be square"):
                validate_source(copied)

    def test_mixed_case_duplicate_icon_cannot_hide_stale_reference(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            page = copied / "index.html"
            original = page.read_text()
            for rel in ("ICON", "IcOn", "APPLE-TOUCH-ICON"):
                page.write_text(original.replace("</head>",
                    '<link rel="' + rel + '" href="github-pages/assets/images/aim-2-hero-dark.png"></head>'))
                with self.subTest(rel=rel), self.assertRaisesRegex(PublicationError, "current square icon"):
                    validate_source(copied)

    def test_assembled_artifact_cannot_revert_to_legacy_preview(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            page = output / "index.html"
            page.write_text(page.read_text().replace(
                'property="og:image" content="' + PUBLIC_ORIGIN + 'github-pages/assets/images/aim-5-preview.png',
                'property="og:image" content="' + PUBLIC_ORIGIN + 'AIM_OG.png'))
            with self.assertRaisesRegex(PublicationError, "preview metadata"):
                validate_artifact(output)

    def _copy_repo(self, temporary: str) -> Path:
        return copy_source_tree(Path(temporary) / "repo")

    def test_publication_artifact_contains_schemas_and_licenses(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            validate_artifact(output)

            install_script = output / "install.sh"
            self.assertTrue(install_script.is_file())
            self.assertTrue(install_script.stat().st_mode & 0o111)
            install_content = install_script.read_text(encoding="utf-8")
            self.assertIn("retired for security", install_content)
            for marker in ("curl ", "tar ", "scripts/aim_install.py", "| bash"):
                self.assertNotIn(marker, install_content)
            self.assertTrue((output / "LICENSE").is_file())
            self.assertTrue((output / "licenses/LICENSE-DOCS").is_file())
            for retired in (
                "github-pages/assets/images/aim-3-autonomy-logo.png",
                "github-pages/assets/images/aim-ui-beta-control-room.png",
                "github-pages/assets/images/portfolio-auto-demo-poster.jpg",
                "github-pages/assets/video/portfolio-auto-demo.mp4",
            ):
                self.assertFalse((output / retired).exists(), retired)
            for relative_path in SCHEMA_RELATIVE_PATHS:
                schema = json.loads(
                    (output / relative_path).read_text(encoding="utf-8")
                )
                self.assertEqual(schema["$id"], expected_schema_id(relative_path))
            manifest = json.loads(
                (output / "release-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["aimVersion"], (REPO_ROOT / "VERSION").read_text().strip())
            self.assertEqual({item["path"] for item in manifest["schemas"]},
                             {p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / "schemas").glob("*.schema.json")})
            self.assertEqual(manifest["runtimeContractVersion"], "2.0")
            self.assertEqual(manifest["runtimeStateSchemaVersion"], "1.0")
            self.assertIn(
                "schemas/aim-runtime-state.schema.json",
                [item["path"] for item in manifest["schemas"]],
            )
            self.assertIn(
                "schemas/aim-portfolio-run.schema.json",
                [item["path"] for item in manifest["schemas"]],
            )
            self.assertEqual(manifest["installerManifestVersion"], "1.0")
            self.assertEqual(manifest["aimUi"]["version"], "1")
            self.assertEqual(manifest["aimUi"]["releaseStage"], "beta")
            self.assertEqual(manifest["aimUi"]["defaultBoard"], "increment")
            self.assertEqual(
                manifest["aimUi"]["availability"],
                "public-skill-and-adaptive-installer",
            )
            self.assertEqual(manifest["aimUi"]["chatLaunch"], "/aim ui")
            self.assertTrue(manifest["aimUi"]["readOnly"])
            self.assertTrue(manifest["aimUi"]["multiEpic"])
            self.assertTrue(manifest["aimUi"]["cardActions"])
            self.assertNotIn("portfolioAutoDemo", manifest["aimUi"])
            self.assertEqual(
                manifest["aimUi"]["repoLaunch"], "python3 scripts/aim_ui.py"
            )
            self.assertEqual(manifest["publicOrigin"], PUBLIC_ORIGIN)
            self.assertEqual(
                manifest["install"]["portableSkillCommand"],
                PUBLIC_SKILL_INSTALL_COMMAND,
            )
            self.assertEqual(
                manifest["install"]["adaptiveSourceCommand"],
                PUBLIC_ADAPTIVE_SOURCE_COMMAND,
            )
            self.assertEqual(
                manifest["install"]["remoteBootstrap"]["status"],
                "retired-fail-closed",
            )
            self.assertIn("publication-artifact", manifest["requiredChecks"])
            self.assertIn("security-review", manifest["requiredChecks"])

    def test_local_finder_metadata_stays_out_of_release_assets(self):
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            meta = Path("github-pages/assets/.DS_Store")
            (copied / meta).write_bytes(b"local metadata")
            output = Path(temporary) / "site"
            build_artifact(copied, output)
            self.assertFalse((output / meta).exists())

    def test_public_install_choices_are_visible_from_public_sources(self) -> None:
        validate_source(REPO_ROOT)
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        index = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
        getting_started = (
            REPO_ROOT / "docs/product/getting-started.md"
        ).read_text(encoding="utf-8")
        platforms = (
            REPO_ROOT / "docs/product/platforms-and-adoption.md"
        ).read_text(encoding="utf-8")

        def collapsed(content: str) -> str:
            return " ".join(content.replace("\\\n", " ").split())

        self.assertIn(PUBLIC_ADAPTIVE_SOURCE_COMMAND, readme)
        self.assertIn(PUBLIC_ADAPTIVE_SOURCE_COMMAND, index)
        self.assertIn(PUBLIC_ADAPTIVE_SOURCE_COMMAND, getting_started)
        self.assertIn(PUBLIC_ADAPTIVE_SOURCE_COMMAND, platforms)
        for content in (readme, index, getting_started, platforms):
            self.assertIn(PUBLIC_SKILL_INSTALL_COMMAND, collapsed(content))
            self.assertNotIn("| bash", content)
        self.assertIn(
            "https://skills.sh/joneri/agile-iteration-method/agile-iteration-method",
            index,
        )
        self.assertIn("## Write for the intended audience", readme)
        self.assertIn("audience-context integrity", readme)
        for identifier in ("ui", "method", "evidence", "start"):
            self.assertIn(f'id="{identifier}"', index)
        self.assertIn("docs/product/aim-ui.md", index)
        self.assertIn(f'src="{PUBLIC_CAMPAIGN_IMAGE_PATH}"', index)
        version = (REPO_ROOT / "VERSION").read_text().strip()
        self.assertIn('<span class="brand-version">Latest</span>', index)
        self.assertIn(f'"softwareVersion": "{version}"', index)
        for capture in PUBLIC_PRODUCT_CAPTURES:
            self.assertIn(f'src="{capture}"', index)
        evidence = json.loads((REPO_ROOT / PUBLIC_EVALUATION_PATH).read_text())
        self.assertIn(f'data-evidence-version="{evidence["latestEvaluatedVersion"]}"', index)
        self.assertNotIn("aim-ui-beta-control-room.png", index)
        self.assertNotIn("portfolio-auto-demo", index)
        self.assertNotIn("aim-ui-beta-control-room.png", readme)
        for command in (
            "/aim upgrade",
            "/aim calibrate-repo",
            "/aim remember-repo",
        ):
            self.assertIn(command, readme)
            self.assertIn(command, index)
            self.assertIn(command, getting_started)
        for content in (readme, index, getting_started):
            self.assertIn("What did we miss here?", collapsed(content))
            self.assertIn("/aim reflect", content)
            self.assertNotIn("/aim reflect-all", content)

    def test_model_choice_leads_to_a_no_spend_school_exercise(self):
        home = (REPO_ROOT / "index.html").read_text()
        school = (REPO_ROOT / "school.html").read_text()
        self.assertIn('href="#model-choice"', home)
        section = home.split('id="model-choice"', 1)[1].split("</section>", 1)[0]
        self.assertIn("separate session", section)
        self.assertIn('href="school.html#budget-lab"', section)
        lab = school.split('id="lesson-4"', 1)[1].split('id="lesson-5"', 1)[0]
        self.assertIn('id="budget-lab"', lab)
        self.assertIn("This example spends no credits", lab)
        self.assertIn('id="budget-answer" role="status"', lab)

    def test_sokoban_report_uses_published_trial_values_and_keeps_the_film_historical(self):
        from statistics import median

        with tempfile.TemporaryDirectory() as temporary:
            site = Path(temporary) / "site"
            build_artifact(REPO_ROOT, site)
            home = (site / "index.html").read_text()
            path = "github-pages/assets/results/sokoban-2026-12-22.json"
            self.assertIn('href="#sokoban-report"', home.split('id="film"', 1)[0])
            report, film = home.split('id="sokoban-report"', 1)[1].split('id="film-results"', 1)
            self.assertIn(f'href="{path}"', report)
            self.assertIn("13 December 2026", film)
            data = json.loads((site / path).read_text())

        groups = data["groups"]
        self.assertEqual([g["date"] for g in groups], ["2026-12-22"] + ["2026-12-13"] * 4)
        for group in groups:
            trials = group["builds"]
            self.assertEqual(len(trials), 3)
            for trial in trials:
                self.assertEqual(set(trial), {"run", "product", "code", "seconds", "tokens", "criticalDefect"})
            row = report.split(f'<th scope="row">{group["method"]}</th>', 1)[1].split("</tr>", 1)[0]
            for metric, unit, fmt in (("product", 1, "g"), ("code", 1, "g"),
                                      ("seconds", 60, ".2f"), ("tokens", 1_000_000, ".2f")):
                values = sorted(t[metric] / unit for t in trials)
                low, mid, high = [format(v, fmt) for v in values]
                self.assertIn(f"<td>{mid}<small>{low}–{high}</small></td>", row)
            self.assertIn(f'<td>{sum(t["criticalDefect"] for t in trials)}/3</td>', row)

        new, old = groups[:2]
        self.assertEqual(old["method"], "AIM 5 RC4")
        for metric, label in (("seconds", "less build time"), ("tokens", "fewer build tokens")):
            current = median(t[metric] for t in new["builds"])
            reference = median(t[metric] for t in old["builds"])
            self.assertIn(f"{1 - current / reference:.0%}</strong> {label}", home)
        self.assertIn("Three builds of one task cannot establish a general speed advantage.", report)
        self.assertIn("How we ran and scored the test", report)
        self.assertNotIn("How did a game pass its tests and still claim a false win?", report)
        self.assertIn("AIM 5.3 candidate", report)
        self.assertNotIn("unreleased", home)

    def test_parallel_stories_example_connects_home_to_school_after_solo_exercise(self):
        home = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
        school = (REPO_ROOT / "school.html").read_text(encoding="utf-8")
        self.assertIn('href="school.html#parallel-stories"', home)
        self.assertIn('id="parallel-stories"', school.split('id="course-finish"', 1)[1])
        example = school.split('id="parallel-stories"', 1)[1].split("</details>", 1)[0]
        for point in ("guest search", "vegetarian", "four invitations", "one decision",
                      "separate deliveries", "one agent", "AIM 5.3"):
            self.assertIn(point, example)
        self.assertIn("AIM 5.0–5.2", school.split('id="install"', 1)[1].split("</section>", 1)[0])

    def test_homepage_explains_how_to_review_one_parallel_delivery(self) -> None:
        home = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
        ui = home.split('id="ui"', 1)[1].split("</section>", 1)[0]
        for step in ("parallel", "/aim ui", "For your review", "Copy review request",
                     "Codex", "Claude Code", "GitHub Copilot", "/aim approvals"):
            self.assertIn(step, ui)
        board = (REPO_ROOT / "aim-ui/app.js").read_text(encoding="utf-8")
        for label in ("For your review", "Copy review request"):
            self.assertIn(label, board)
        self.assertIn("/aim approvals", (REPO_ROOT / "school.html").read_text(encoding="utf-8"))

    def test_brand_artwork_has_release_dimensions_and_versionless_inventory(self) -> None:
        validate_source(REPO_ROOT)
        inventory = (
            REPO_ROOT / "github-pages/assets/images/README.md"
        ).read_text(encoding="utf-8")
        self.assertIn("Brand artwork version policy: versionless", inventory)
        self.assertIn("contain no product version", inventory)
        self.assertIn("aim-5-logo.png", inventory)
        self.assertIn("aim-ui-story-board.png", inventory)
        self.assertIn("aim-ui-story-dependencies.png", inventory)

    def test_changed_aim_5_campaign_artwork_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            artwork = copied / PUBLIC_CAMPAIGN_IMAGE_PATH
            payload = bytearray(artwork.read_bytes())
            payload[-1] ^= 1
            artwork.write_bytes(payload)

            with self.assertRaisesRegex(PublicationError, "press kit does not match|campaign artwork changed"):
                validate_source(copied)

    def test_single_installation_has_terminal_and_self_contained_agent_routes(self) -> None:
        import html
        import re
        index = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
        setup = index[index.index('<header class="hero-intro"'):index.index("</header>")]
        self.assertIn('id="terminal-install"', setup)
        self.assertIn('id="agent-install"', setup)
        self.assertIn('data-copy="terminal-command"', setup)
        self.assertIn('data-copy="agent-prompt"', setup)
        self.assertIn(PUBLIC_SKILL_INSTALL_COMMAND, setup)
        self.assertEqual(index.count('id="terminal-install"'), 1)
        self.assertEqual(index.count('id="agent-install"'), 1)
        prompt = (REPO_ROOT / "github-pages/assets/aim-install-agent.txt").read_text().strip()
        displayed = re.search(r'<code id="agent-prompt">(.*?)</code>', setup, re.S)
        self.assertIsNotNone(displayed)
        self.assertEqual(html.unescape(displayed.group(1)), prompt)
        self.assertIn(PUBLIC_SKILL_INSTALL_COMMAND, prompt)
        for instruction in ("project scope", "/aim calibrate-repo", "outcome", "session restart"):
            self.assertIn(instruction, prompt)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            self.assertEqual((output / "github-pages/assets/aim-install-agent.txt").read_text().strip(), prompt)

    def test_press_downloads_match_their_sources(self) -> None:
        validate_source(REPO_ROOT)
        with zipfile.ZipFile(REPO_ROOT / PUBLIC_PRESS_KIT_PATH) as archive:
            self.assertEqual(set(archive.namelist()), PUBLIC_PRESS_MEMBERS)
            self.assertEqual(archive.read("aim-5-logo.png"), (REPO_ROOT / PUBLIC_CAMPAIGN_IMAGE_PATH).read_bytes())
            self.assertIn(b"Agile Iteration Method (AIM)", archive.read("aim-5-press-kit.txt"))

    def test_film_player_update_requires_a_fresh_script_url(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            script = copied / PUBLIC_SITE_ASSETS[1]
            script.write_text(script.read_text() + "\n// updated player\n")
            with self.assertRaisesRegex(PublicationError, "asset URL is missing or stale"):
                validate_source(copied)

    def test_missing_install_script_blocks_assembled_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            (output / PUBLIC_SITE_ASSETS[1]).unlink()
            with self.assertRaisesRegex(PublicationError, "interactive site asset is missing"):
                validate_artifact(output)

    def test_missing_press_member_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            archive_path = copied / PUBLIC_PRESS_KIT_PATH
            with zipfile.ZipFile(archive_path) as archive:
                members = {name: archive.read(name) for name in archive.namelist() if name != "logo-generation.txt"}
            with zipfile.ZipFile(archive_path, "w") as archive:
                for name, content in members.items():
                    archive.writestr(name, content)
            with self.assertRaisesRegex(PublicationError, "missing, unexpected or corrupt"):
                validate_source(copied)

    def test_unlabelled_capture_stale_comparison_and_broken_section_link_are_rejected(self) -> None:
        evidence = json.loads((REPO_ROOT / PUBLIC_EVALUATION_PATH).read_text())
        evaluated = evidence["latestEvaluatedVersion"]
        reference = evidence["referenceVersion"]
        for before, after, expected in (
            ('data-product-capture="example"', 'data-product-capture="live"', "example caption"),
            ('AIM UI 5.2.0 · Party planner example. Guest search and menu labels are in progress while the invitation is ready for review.', 'Actual AIM UI 4.1.0 · Live project.', "example caption"),
            (f'data-evidence-version="{evaluated}"', 'data-evidence-version="unassessed"', "tested AIM version"),
            (reference, "unattributed-reference", "tested AIM version"),
            ('href="#start"', 'href="#missing"', "broken section link"),
        ):
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temporary:
                copied = self._copy_repo(temporary)
                index = copied / "index.html"
                content = index.read_text(encoding="utf-8")
                self.assertIn(before, content, "The negative-case mutation must match current markup")
                index.write_text(content.replace(before, after), encoding="utf-8")
                with self.assertRaisesRegex(PublicationError, expected):
                    validate_source(copied)

    def test_missing_product_capture_blocks_assembled_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            (output / PUBLIC_PRODUCT_CAPTURES[0]).unlink()
            with self.assertRaisesRegex(PublicationError, "AIM UI capture is missing"):
                validate_artifact(output)

    def test_missing_graph_capture_blocks_source_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            (copied / "github-pages/assets/images/aim-ui-story-dependencies.png").unlink()
            with self.assertRaisesRegex(PublicationError, "AIM UI capture is missing"):
                validate_source(copied)

    def test_product_capture_requires_accessible_description(self) -> None:
        import re
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            page = copied / "index.html"
            markup = page.read_text()
            markup, count = re.subn(
                r'(<img src="' + re.escape(PUBLIC_PRODUCT_CAPTURES[0]) + r'"[^>]*?alt=")[^"]*',
                r'\1', markup,
            )
            self.assertEqual(count, 1)
            page.write_text(markup)
            with self.assertRaisesRegex(PublicationError, "alt text"):
                validate_source(copied)

    def test_missing_versionless_artwork_policy_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            inventory = copied / "github-pages/assets/images/README.md"
            inventory.write_text(
                inventory.read_text(encoding="utf-8").replace(
                    "Brand artwork version policy: versionless",
                    "Brand artwork version policy: unspecified",
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(PublicationError, "declare the artwork versionless"):
                validate_source(copied)

    def test_changed_brand_artwork_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            artwork = copied / "AIM_OG.png"
            payload = bytearray(artwork.read_bytes())
            payload[-1] ^= 1
            artwork.write_bytes(payload)

            with self.assertRaisesRegex(
                PublicationError,
                "differs from the approved versionless source",
            ):
                validate_source(copied)

    def test_stale_brand_artwork_version_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            index = copied / "index.html"
            index.write_text(
                index.read_text(encoding="utf-8").replace(
                    f'"softwareVersion": "{(REPO_ROOT / "VERSION").read_text().strip()}"',
                    '"softwareVersion": "2.7"',
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(
                PublicationError, "softwareVersion must match VERSION"
            ):
                validate_source(copied)

    def test_public_evaluation_headline_must_match_its_measured_row(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            path = copied / PUBLIC_EVALUATION_PATH
            evidence = json.loads(path.read_text())
            evidence["latestProductScore"] = 100
            path.write_text(json.dumps(evidence))
            with self.assertRaisesRegex(PublicationError, "headline score differs"):
                validate_source(copied)

    def test_evaluation_rejects_boolean_nonfinite_and_out_of_range_scores(self) -> None:
        from aim_publication import _evaluation_contract
        original = json.loads((REPO_ROOT / PUBLIC_EVALUATION_PATH).read_text())
        for invalid in (True, False, float("nan"), float("inf"), -1, 101):
            with self.subTest(score=invalid), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = root / PUBLIC_EVALUATION_PATH
                path.parent.mkdir(parents=True)
                evidence = json.loads(json.dumps(original))
                for prefix, version_key in (("latest", "latestEvaluatedVersion"), ("reference", "referenceVersion")):
                    evidence[prefix + "ProductScore"] = invalid
                    next(row for row in evidence["rows"] if row["version"] == evidence[version_key])["score"] = invalid
                path.write_text(json.dumps(evidence))
                with self.assertRaisesRegex(PublicationError, "finite numbers"):
                    _evaluation_contract(root)

    def test_release_prerelease_flags_with_stubbed_github_cli(self) -> None:
        workflow = (REPO_ROOT / ".github/workflows/release.yml").read_text()
        block = workflow.split("      - name: Publish GitHub Release", 1)[1].split("run: |", 1)[1]
        # Only run this step's script, excluding the next workflow job.
        block = textwrap.dedent(block.split("\n  skills-catalog:", 1)[0])
        stub = '''gh() {
          printf '%s\n' "$*" >> "$AIM_RELEASE_TEST_LOG"
          if [[ "$1 $2" == "release view" ]]; then return "$AIM_RELEASE_TEST_EXISTS"; fi
        }
'''
        for version in ("v4.4.0-rc.12", "v4.4.0"):
            for existing in (0, 1):
                with self.subTest(version=version, existing=existing), tempfile.TemporaryDirectory() as temporary:
                    log = Path(temporary) / "commands.txt"
                    output = Path(temporary) / "step-output.txt"
                    output.touch()
                    env = dict(os.environ, AIM_RELEASE_TEST_LOG=str(log), AIM_RELEASE_TEST_EXISTS=str(existing),
                               GITHUB_OUTPUT=str(output), GITHUB_RUN_ATTEMPT="2")
                    result = subprocess.run(["bash", "-c", stub + block.replace("${{ steps.version.outputs.version }}", version)],
                                            env=env, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    commands = log.read_text().splitlines()
                    # A nonzero exit from gh release view means we created a new release.
                    self.assertEqual(output.read_text().strip(), "created_in=2" if existing else "")
                    mutations = [line for line in commands if line.startswith(("release create", "release edit"))]
                    if "-" in version:
                        self.assertTrue(mutations)
                        self.assertTrue(all("--prerelease" in line and "--latest=false" in line for line in mutations))
                    else:
                        self.assertTrue(mutations)
                        self.assertTrue(all("--prerelease=false" in line and "--latest" in line
                                            and "--latest=false" not in line for line in mutations))

    def test_schema_id_drift_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            schema_path = copied / SCHEMA_RELATIVE_PATHS[0]
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            schema["$id"] = "https://example.invalid/profile.schema.json"
            schema_path.write_text(json.dumps(schema), encoding="utf-8")

            with self.assertRaisesRegex(PublicationError, r"\$id must be"):
                validate_source(copied)

    def test_missing_public_source_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            (copied / "robots.txt").unlink()
            with self.assertRaisesRegex(PublicationError, "robots.txt"):
                validate_source(copied)

    def test_remote_downloading_bootstrap_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            install_script = copied / "install.sh"
            install_script.write_text(
                install_script.read_text(encoding="utf-8")
                + "\ncurl https://example.invalid/archive.tar.gz\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(PublicationError, "download remote code"):
                validate_source(copied)

    def test_remote_execution_bootstrap_blocks_publication(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            install_script = copied / "install.sh"
            install_script.write_text(
                install_script.read_text(encoding="utf-8")
                + "\npython3 scripts/aim_install.py\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(PublicationError, "execute repository code"):
                validate_source(copied)

    def test_incomplete_assembled_artifact_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            build_artifact(REPO_ROOT, output)
            (output / SCHEMA_RELATIVE_PATHS[1]).unlink()
            with self.assertRaisesRegex(PublicationError, "incomplete"):
                validate_artifact(output)

    def test_builder_refuses_nonempty_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            output.mkdir()
            (output / "keep.txt").write_text("do not delete\n", encoding="utf-8")
            with self.assertRaisesRegex(PublicationError, "nonempty"):
                build_artifact(REPO_ROOT, output)
            self.assertEqual(
                (output / "keep.txt").read_text(encoding="utf-8"),
                "do not delete\n",
            )

    def test_missing_security_review_blocks_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            (copied / "docs/security/release-review.json").unlink()
            with self.assertRaisesRegex(PublicationError, "security review"):
                validate_source(copied)

    def test_pages_workflow_depends_on_reusable_release_gate(self) -> None:
        pages = (REPO_ROOT / ".github/workflows/publish-pages.yml").read_text(
            encoding="utf-8"
        )
        release = (
            REPO_ROOT / ".github/workflows/release-readiness.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("uses: ./.github/workflows/release-readiness.yml", pages)
        self.assertIn("needs: release-gate", pages)
        self.assertIn(
            "python3 scripts/validate_publication.py --output site", pages
        )
        for marker in (
            "workflow_call:",
            "workflow_dispatch:",
            "python3 scripts/aim_security_review.py check",
            "python3 -m compileall -q scripts tests",
            "python3 -m unittest discover -s tests -v",
            "python3 scripts/build_public_skill.py --check",
            "python3 scripts/validate_public_skill_cli.py --source .",
            "python3 scripts/audit_documentation.py .",
            "python3 scripts/validate_aim_runtime.py . --release",
            "python3 scripts/validate_publication.py --output site",
            "include-hidden-files: true",
        ):
            self.assertIn(marker, release)

    def test_release_workflow_publishes_versioned_assets_after_gate(self) -> None:
        release_workflow = (
            REPO_ROOT / ".github/workflows/release.yml"
        ).read_text(encoding="utf-8")
        for marker in (
            'tags:',
            '- "v*"',
            "uses: ./.github/workflows/release-readiness.yml",
            "needs: release-gate",
            "python3 scripts/validate_publication.py --output site",
            "aim-skill-${version}.sha256",
            "SHA256SUMS",
            "aim-pages-${version}.tar.gz",
            "aim-install-${version}.sh",
            "aim-release-manifest-${version}.json",
            "gh release create",
            "gh release upload",
            "--verify-tag",
            'declared="v$(tr -d',
            "REQUESTED_VERSION: ${{ inputs.version }}",
            'version="${REQUESTED_VERSION}"',
            'git rev-parse "${version}^{commit}"',
            "Checked-out source does not match release tag",
        ):
            self.assertIn(marker, release_workflow)
        run_blocks = release_workflow.split("run: |", 1)[1]
        self.assertNotIn("${{ inputs.version }}", run_blocks)
        requested_ref = (
            "${{ github.event_name == 'workflow_dispatch' "
            "&& inputs.version || github.ref }}"
        )
        self.assertIn(
            "release-gate:\n"
            "    uses: ./.github/workflows/release-readiness.yml\n"
            "    with:\n"
            f"      release_ref: {requested_ref}",
            release_workflow,
        )
        self.assertIn(
            "- name: Checkout\n"
            "        uses: actions/checkout@v4\n"
            "        with:\n"
            "          fetch-depth: 0\n"
            f"          ref: {requested_ref}",
            release_workflow,
        )

        readiness_workflow = (
            REPO_ROOT / ".github/workflows/release-readiness.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("release_ref:", readiness_workflow)
        self.assertIn("ref: ${{ inputs.release_ref || github.ref }}", readiness_workflow)

    def test_release_validator_passes_without_local_runtime_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied = self._copy_repo(temporary)
            completed = subprocess.run(
                [
                    sys.executable,
                    str(copied / "scripts/validate_aim_runtime.py"),
                    str(copied),
                    "--release",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stdout)
        self.assertIn("release mode: local .aim runtime workspace is optional", completed.stdout)
        self.assertIn("Release readiness: PASS", completed.stdout)


if __name__ == "__main__":
    unittest.main()
