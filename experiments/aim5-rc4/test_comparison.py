import copy
import unittest
from comparison import METHODS, decision, stats, baselines


class LaunchTests(unittest.TestCase):
    def setUp(self):
        old = baselines()
        self.groups = {k: stats([t for t in old if t["method"] == k]) for k in METHODS if k != "rc4"}
        trial = copy.deepcopy(self.groups["rc2"])
        trial["criticalProducts"] = 0
        trial["metrics"]["product"]["median"] = 85
        trial["metrics"]["code"]["median"] = 73
        self.groups["rc4"] = trial

    def test_both_strict_leads(self):
        self.assertTrue(decision(self.groups)["releaseConditionMet"])
        for axis, points in (("product", 84), ("code", 72)):
            groups = copy.deepcopy(self.groups)
            groups["rc4"]["metrics"][axis]["median"] = points
            self.assertFalse(decision(groups)["releaseConditionMet"])

    def test_one_critical_or_incomplete_prevents_launch(self):
        for key, value in (("incomplete", ["run-21"]), ("criticalProducts", 1)):
            groups = copy.deepcopy(self.groups)
            groups["rc4"][key] = value
            self.assertFalse(decision(groups)["releaseConditionMet"])

    def test_duration_is_separate(self):
        self.groups["rc4"]["metrics"]["seconds"]["median"] = 3600
        self.assertTrue(decision(self.groups)["releaseConditionMet"])

    def test_missing_assessment_stays_unknown(self):
        rows = [r for r in baselines() if r["method"] == "rc2"]
        rows[1].update(assessment=None, issues=["missing"])
        self.assertIsNone(stats(rows)["metrics"]["product"]["median"])
