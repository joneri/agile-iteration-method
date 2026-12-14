"""Synthetic inputs. No model calls, local account or study output needed."""
import unittest
from scoring import METHODS, summary, total


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id=f"{m}-{n}", repeat=n, method=m, product=90, code=80,
                          coverage={"pass": 37}, criticalFailures=[], judge=f"judge-{m}-{n}",
                          issues=[], seconds=1, tokens=None) for m in METHODS for n in (1, 2, 3)]
        self.candidate = [r for r in self.rows if r["method"] == "candidate"]
        for row in self.candidate:
            row.update(product=92, code=82, seconds=100)

    def test_strict_win_even_if_slower(self):
        self.assertTrue(summary(self.rows)["releaseConditionMet"])

    def test_tie_on_either_metric_is_insufficient(self):
        for row in self.candidate[:2]:
            row["code"] = 80
        self.assertFalse(summary(self.rows)["releaseConditionMet"])

    def test_critical_failure_blocks_even_if_on_outlier(self):
        self.candidate[2]["criticalFailures"].append("Loss of saved levels")
        self.assertFalse(summary(self.rows)["releaseConditionMet"])

    def test_competitor_coverage_also_matters(self):
        self.rows[0].update(product=None, coverage={"pass": 36, "not_observed": 1})
        result = summary(self.rows)
        self.assertEqual(result["coverageGaps"], [self.rows[0]["id"]])
        self.assertIsNone(result["groups"]["aim"]["product"]["median"])
        self.assertFalse(result["releaseConditionMet"])
        self.assertIsNone(total({"a": {"points": None}, "b": {"points": 30}}))

    def test_duplicate_judge_is_invalid(self):
        self.rows[0]["judge"] = self.rows[1]["judge"]
        with self.assertRaises(ValueError):
            summary(self.rows)

    def test_missing_model_verification_cannot_win(self):
        self.rows[0]["issues"] = ["missing model"]
        self.assertFalse(summary(self.rows)["releaseConditionMet"])

    def test_one_outlier_cannot_win_the_median(self):
        for row in self.candidate[:2]:
            row["product"] = 87
        self.candidate[2]["product"] = 100
        self.assertEqual(summary(self.rows)["leaders"]["product"], ["aim", "bare", "pocock", "superpowers"])
        self.assertFalse(summary(self.rows)["releaseConditionMet"])


if __name__ == "__main__":
    unittest.main()
