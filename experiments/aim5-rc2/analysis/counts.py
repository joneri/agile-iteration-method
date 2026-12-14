"""Descriptive counts from the frozen assessments. No product or model calls."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from compare import COHORTS, HISTORICAL, RESULTS, RUBRIC, compare, read, require


def counts():
    data = read(RESULTS)
    summary = compare(data)
    require(summary == data["comparison"], "Reported statistics differ")
    rubric = read(RUBRIC)
    dimensions = {item["id"]: item["dimension"] for item in rubric["requirementMatrix"]
                  if item["phase"] == "phase2"}
    rows = {r["id"]: r["assessment"] for r in read(HISTORICAL)["trials"] + data["trials"]}
    output = {}
    for label, ids in COHORTS.items():
        require(not summary[label]["incomplete"], "Incomplete cohort")
        requirements = [item for key in ids for item in rows[key]["requirements"]]
        groups = {name: [r for r in requirements if dimensions[r["id"]] == name]
                  for name in sorted(set(dimensions.values()))}
        for key in ("P2-REGRESSION-2", "P2-REGRESSION-3", "P2-REGRESSION-5",
                    "P2-REGRESSION-6", "P2-REPLAY-4", "P2-REPLAY-5", "P2-REPLAY-7"):
            groups[key] = [r for r in requirements if r["id"] == key]
        groups["usability"] = [r for r in requirements if "-USABILITY-" in r["id"]]
        output[label] = {key: dict(Counter(item["status"] for item in group))
                         for key, group in groups.items()}
    return output


if __name__ == "__main__":
    print(json.dumps(counts(), indent=2))
