"""Small offline checks for the three-version comparison. No builder or judge calls."""
import copy
import unittest

from compare import (COHORTS, HISTORICAL, PROTOCOL, RUBRIC, compare, digest, portable_hash,
                     read, summarize)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        old = read(HISTORICAL)
        # Reuse the shape of the earlier rows to exercise the join in memory.
        self.rows = [copy.deepcopy(r) for r in old["trials"] if r["method"] == "candidate"]
        for n, row in enumerate(self.rows):
            row.update(id=COHORTS["RC2"][n], method="rc2", sample=f"example-{n}", judge=f"judge-{n}")
        self.data = {k: old[k] for k in ("builder", "judge", "effort")}
        self.data.update(historicalResults=digest(HISTORICAL.read_bytes()),
                         protocol=digest(PROTOCOL.read_bytes()), rubric=digest(RUBRIC.read_bytes()),
                         candidatePackage="synthetic", trials=self.rows)

    def test_reuses_only_original_aim_reviews_and_keeps_flags_separate(self):
        groups = compare(self.data)
        self.assertEqual(groups["4.9"]["metrics"]["product"]["median"], 83)
        self.assertEqual(groups["RC1"]["metrics"]["code"]["median"], 57)
        self.assertEqual(groups["RC1"]["criticalProducts"], 3)
        self.assertEqual(groups["RC1"]["criticalFlags"], 4)

    def test_unknown_stays_unknown(self):
        record = self.rows[0]["assessment"]
        item = next(i for i in record["requirements"] if i["id"] == "P2-REPLAY-7")
        item.update(status="not_observed", limitations="No browser")
        record["product"]["P2-REPLAY"].update(status="not_observed", points=None, limitations="No browser")
        self.rows[0]["portableSha256"] = portable_hash(record)
        group = compare(self.data)["RC2"]
        self.assertEqual(group["incomplete"], ["run-16"])
        self.assertIsNone(group["metrics"]["product"]["median"])
        self.assertEqual(group["metrics"]["code"]["median"], 57)

    def test_cannot_reuse_old_judge_or_replace_a_run(self):
        for key in ("judge", "id", "sample", "repeat"):
            with self.subTest(key=key):
                altered = copy.deepcopy(self.data)
                altered["trials"][1][key] = altered["trials"][0][key]
                with self.assertRaises(ValueError):
                    compare(altered)
        self.rows[0]["judge"] = read(HISTORICAL)["trials"][0]["judge"]
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_changed_evidence_is_detected(self):
        self.rows[0]["assessment"]["requirements"][0]["evidence"] = "revised"
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_time_cannot_change_quality_scores(self):
        initial = summarize(self.rows)
        for row in self.rows:
            row.update(phase1=1, phase2=1, tokens=None)
        result = summarize(self.rows)
        self.assertEqual(result["metrics"]["product"], initial["metrics"]["product"])
        self.assertEqual(result["metrics"]["code"], initial["metrics"]["code"])
        self.assertIsNone(result["metrics"]["tokens"]["median"])


if __name__ == "__main__":
    unittest.main()
