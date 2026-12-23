"""Standing project obligations through the normal Native planning and review paths."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_aim_core_continuation as current
import test_aim_delivery_quality as quality
import test_aim_stories as fixture
import aim_stories as stories
from aim_quality.focus import delivery_advice

RULE = dict(id="QC-PLAYBACK", paths=["app.py"],
            requirement="Review the full reach through contact in the normal camera.",
            expected=dict(wholeBody="reviewed", contact="maintained"),
            observation=dict(wholeBody=dict(pointer="/wholeBody"), contact=dict(pointer="/contact")))
CHECK = dict(id=RULE["id"], stage="delivery", kind="behavior", criteria=[], goalIds=[],
             workload="Reach and grip", environment="Normal camera", method="Play the entire movement",
             expected=RULE["expected"], observation=RULE["observation"])
EXCLUSION = dict(id=RULE["id"], path="app.py", change="Correct Swedish subtitle spelling",
                 reason="Only caption text changed. Pose tracks and contact timing are unchanged.")


def declare(case, *rules):
    (case.repo / "aim.checks.json").write_text(json.dumps(dict(version=1, checks=list(rules))))


class NativeProjectChecks(unittest.TestCase):
    setUp = current.CoreContinuationTests.setUp
    artifact = current.CoreContinuationTests.artifact
    mutate = current.CoreContinuationTests.mutate
    authority = current.CoreContinuationTests.authority
    current_plan = current.CoreContinuationTests.current_plan
    active = current.CoreContinuationTests.active
    checkpoint = current.CoreContinuationTests.checkpoint
    review = current.CoreContinuationTests.review
    go = current.CoreContinuationTests.go
    next = current.CoreContinuationTests.next
    reject = current.CoreContinuationTests.reject

    def test_current_plan_cannot_omit_or_weaken_playback(self):
        declare(self, RULE)
        before = (self.repo / stories.FILE).read_bytes()
        for checks in ([], [dict(CHECK, stage="core")], [dict(CHECK, observation={
                "wholeBody": {"pointer": "/wrist"}, "contact": {"pointer": "/contact"}})],
                       [dict(CHECK, expected=dict(wholeBody="open", contact="maintained"))]):
            self.delivery_checks = checks
            with self.assertRaisesRegex(stories.StoryError, "QC-PLAYBACK"):
                self.current_plan()
            self.assertEqual(before, (self.repo / stories.FILE).read_bytes())
        self.delivery_checks = [CHECK]
        self.current_plan()
        saved = json.loads((self.repo / stories.FILE).read_text())["deliveries"][0]
        self.assertEqual(saved["qualityPlan"]["projectChecks"]["rules"], [RULE])
        self.assertEqual(stories.digest(stories._scope(saved)), saved["scopeSha256"])
        self.assertEqual(stories.review_requirements(saved, self.repo)["projectChecks"], [RULE])

    def test_open_playback_blocks_even_after_technical_success_and_independent_review(self):
        declare(self, RULE)
        self.delivery_checks = [CHECK]
        self.active()
        self.checkpoint()
        self.assertEqual(self.next()["context"]["assignment"]["projectChecks"], [RULE])
        self.review()
        self.go("expand-first", {})
        self.go("finish-first", dict(sourcePaths=["app.py"], evidence=[self.evidence]))
        self.go("start-review", dict(session="independent-reviewer", actionKey="review-first"))
        self.mutate("activity", dict(deliveryId="DI-1", activityId="integrate-review",
            session="independent-reviewer", attempt=1, status="completed",
            sourcePaths=["app.py"], evidence=[self.evidence]))
        ref = self.document["deliveries"][0]["activityReceipts"][-1]["evidence"][0]
        self.mutate("review", dict(deliveryId="DI-1", sourcePaths=["app.py"]))
        result = stories.execute(self.repo, "validate", dict(deliveryId="DI-1", evidence=[ref]), self.token)
        self.token, self.document = result["storeSha256"], result["document"]
        delivery = self.document["deliveries"][0]
        request = dict(deliveryId="DI-1", evidence=[self.evidence],
                       criteria=fixture.StoryDeliveryTests.criterion_evidence(self))
        self.reject("acceptance", request, "QC-PLAYBACK unmeasured")
        for state in ("open", "reviewed"):
            raw = self.artifact(state + ".json", json.dumps(dict(wholeBody=state, contact="maintained")))
            report = dict(qualityMeasurementVersion="1.0", measurements=[], qualityCheckVersion="1.0",
                context=dict(scopeSha256=delivery["scopeSha256"],
                             productBindingsSha256=stories.digest(delivery["productBindings"])),
                checks=[dict(checkId=RULE["id"], raw=raw)])
            request["qualityMeasurements"] = [self.artifact(state + "-report.json", json.dumps(report))]
            if state == "open":
                self.reject("acceptance", request, "QC-PLAYBACK failed")
            else:
                self.mutate("acceptance", request)
        saved = stories.load(self.repo)[0]["deliveries"][0]
        self.assertEqual(saved["status"], "acceptance")
        self.assertNotIn("acceptance", saved)
        (self.repo / "app.py").write_text("changed = True")
        self.reject("accept", dict(deliveryId="DI-1", authority=self.authority(saved["acceptanceSha256"])),
                    "changed|stale")

    def test_direct_advice_is_scoped_and_not_truncated_like_hints(self):
        declare(self, *(dict(RULE, id="QC-SCENE-" + str(i)) for i in range(9)))
        self.assertEqual(len(delivery_advice(self.repo, ["app.py"], direct=True)["projectChecks"]), 9)
        self.assertNotIn("projectChecks", delivery_advice(self.repo, ["docs/manual.md"], direct=True))
        self.assertEqual(len(delivery_advice(self.repo, direct=True)["projectChecks"]), 9)

    def test_crossing_into_previously_unaffected_sources_requires_replanning(self):
        declare(self, dict(RULE, paths=["scenes"]))
        self.active()
        frozen = self.document["deliveries"][0]["qualityPlan"]["projectChecks"]
        self.assertEqual(frozen, dict(rules=[], outside={"QC-PLAYBACK": ["scenes"]}))
        original = (self.repo / "aim.checks.json").read_bytes()
        (self.repo / "aim.checks.json").unlink()
        self.reject("core-checkpoint", dict(deliveryId="DI-1", activityId="implement", attempt=1,
                    sourcePaths=["app.py"], evidence=[self.evidence]), "aim.checks.json")
        (self.repo / "aim.checks.json").write_bytes(original)
        self.checkpoint()
        self.review()
        self.go("expand", {})
        self.go("finish", dict(sourcePaths=["app.py"], evidence=[self.evidence]))
        (self.repo / "aim.checks.json").unlink()
        self.go("start-review", dict(session="independent-reviewer", actionKey="review"))
        self.mutate("activity", dict(deliveryId="DI-1", activityId="integrate-review",
            session="independent-reviewer", attempt=1, status="completed",
            sourcePaths=["app.py"], evidence=[self.evidence]))
        (self.repo / "scenes").mkdir()
        (self.repo / "scenes/arm.py").write_text("pose = 1")
        self.reject("review", dict(deliveryId="DI-1", sourcePaths=["app.py", "scenes/arm.py"]),
                    "QC-PLAYBACK")

    def test_no_opt_in_no_extra_context_fields_profile_or_report(self):
        (self.repo / "AGENTS.md").write_text("Always check the camera")
        from aim_installer.seed import shared_profile_seed
        (self.repo / "aim.profile.yaml").write_text(shared_profile_seed())
        with patch("aim_quality.profiles.read_repo_profile", side_effect=AssertionError), \
                patch("aim_quality.project_checks.select", side_effect=AssertionError):
            self.current_plan()
        d = stories.load(self.repo)[0]["deliveries"][0]
        self.assertNotIn("projectChecks", d["qualityPlan"])
        self.assertNotIn("projectChecks", stories.review_requirements(d, self.repo))
        for direct in (True, False):
            advice = delivery_advice(self.repo, direct=direct)
            self.assertEqual(set(advice), {"advisoryOnly", "checks", "capabilities", "localities",
                             "tests", "risks", "rules", "projectSkills", "lessons", "warnings", "testHints"})
        self.assertFalse((self.repo / "aim.checks.json").exists())
        self.assertEqual(self.document["revision"], 2)
        self.assertEqual(d["status"], "planned")
        declare(self, RULE)
        self.assertEqual(stories.load(self.repo)[0]["deliveries"][0], d)


class ProjectExclusions(unittest.TestCase):
    setUp = quality.DeliveryQualityTests.setUp
    artifact = quality.DeliveryQualityTests.artifact
    mutate = quality.DeliveryQualityTests.mutate
    authority = quality.DeliveryQualityTests.authority
    plan_request = quality.DeliveryQualityTests.plan_request
    unchanged_failure = quality.DeliveryQualityTests.unchanged_failure
    measure_core = quality.DeliveryQualityTests.measure_core
    report = quality.DeliveryQualityTests.report
    current_bindings = quality.DeliveryQualityTests.current_bindings

    def test_exclusion_needs_specific_change_and_independent_source_review(self):
        declare(self, RULE)
        req = self.plan_request()
        plan = req["qualityPlan"]
        for bad in (dict(id=RULE["id"], reason="non-motion"),
                    dict(EXCLUSION, path="other.py"), dict(EXCLUSION, reason="N/A"),
                    dict(EXCLUSION, id="QC-UNKNOWN")):
            plan["projectExclusions"] = [bad]
            self.unchanged_failure("plan", req, "exclusion")
        plan["projectExclusions"] = [EXCLUSION]
        plan["reviewPolicy"] = dict(mode="self", reason="Only subtitles")
        self.unchanged_failure("plan", req, "independent")
        plan["reviewPolicy"] = dict(mode="independent")
        self.mutate("plan", req)
        d = stories.load(self.repo)[0]["deliveries"][0]
        self.mutate("approve", dict(deliveryId="DI-1", authority=self.authority(d["scopeSha256"])))
        self.measure_core()
        self.mutate("review", dict(deliveryId="DI-1", sourcePaths=["app.py"]))
        outcome = dict(status="met", summary="Observed the caption change against the request.")
        for reviews in (None, [], [dict(id=RULE["id"], path="other.py", observation="Only text changed")]):
            if reviews is not None:
                outcome["projectExclusions"] = reviews
            ref = fixture.review_evidence(self, outcomeAssessment=outcome)
            self.unchanged_failure("validate", dict(deliveryId="DI-1", evidence=[ref]), "exclusion")
        outcome["projectExclusions"] = [dict(id=RULE["id"], path="app.py",
            observation="Compared the caption edit with the request. Arm and camera tracks are identical.")]
        ref = fixture.review_evidence(self, outcomeAssessment=outcome)
        self.mutate("validate", dict(deliveryId="DI-1", evidence=[ref]))
        self.assertEqual(stories.load(self.repo)[0]["deliveries"][0]["status"], "validation")

    def test_helper_and_legacy_plan_do_not_bypass_declarations(self):
        declare(self, RULE)
        req = self.plan_request()
        with self.assertRaisesRegex(stories.StoryError, "QC-PLAYBACK"):
            stories.validate_quality_plan(req["qualityPlan"], req["qualityGoals"], self.document["stories"][:2],
                                          require_current_contract=True, repo=self.repo)
        self.unchanged_failure("plan", req, "QC-PLAYBACK")
        req["qualityPlan"]["projectChecks"] = dict(rules=[], outside=[])
        self.unchanged_failure("plan", req, "projectChecks")

    def test_portable_cli_reads_target_even_when_called_from_elsewhere(self):
        declare(self, RULE)
        helper = fixture.ROOT / "skills/agile-iteration-method/scripts/aim_stories.py"
        before = (self.repo / stories.FILE).read_bytes()
        result = subprocess.run([sys.executable, "-E", "-B", str(helper), "--repo", str(self.repo),
                                 "plan", "--expected-sha256", self.token],
                                cwd=self.repo.parent, text=True, capture_output=True,
                                input=json.dumps(self.plan_request()), timeout=10)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("QC-PLAYBACK", result.stderr + result.stdout)
        self.assertEqual(before, (self.repo / stories.FILE).read_bytes())

    def test_invalid_or_linked_declarations_never_silently_disable_checks(self):
        path = self.repo / "aim.checks.json"
        for data in ("{", '{"version":1,"version":1,"checks":[]}',
                     json.dumps(dict(version=1, checks=[RULE, RULE])),
                     json.dumps(dict(version=1, checks=[dict(RULE, command="run me")]))):
            path.write_text(data)
            self.unchanged_failure("plan", self.plan_request(), "aim.checks.json")
        path.unlink()
        path.symlink_to(self.repo / "missing.json")
        self.unchanged_failure("plan", self.plan_request(), "link|aim.checks.json")
