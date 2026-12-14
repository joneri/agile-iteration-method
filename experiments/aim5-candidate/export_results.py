"""Export reviewed results without builder sessions, account data or machine paths."""
import hashlib
import json

from campaign import HERE, OUT, pilot, read, require, sha
from verify_results import verify


def main():
    report = read(OUT / "comparison.json")
    require(read(OUT / "scoring-lock.json") == {n: sha(HERE / n) for n in ("results.py", "scoring.py")},
            "Decision code changed")
    traces = read(OUT / "trace-audit.json")
    for row in report["trials"]:
        source = OUT / "judging" / row["sample"] / "assessment.json"
        require(sha(source) == row["assessmentSha256"], "Review has changed")
        row["judge"] = hashlib.sha256(row["judge"].encode()).hexdigest()
        row["browser"] = traces[row["sample"]]
        row["assessment"] = read(source)
        raw = (json.dumps(row["assessment"], ensure_ascii=False, indent=2) + "\n").encode()
        row["portableSha256"] = hashlib.sha256(raw).hexdigest()
        for key in ("codeDimensions", "coverage", "gaps", "limitations", "criticalFailures",
                    "product", "code", "seconds"):
            del row[key]
    verify(report)
    pilot.save(HERE / "results-2026-12-13.json", report)


if __name__ == "__main__":
    main()
