"""Recompute the follow-up analysis offline without touching any study artifacts."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

STUDY = Path(__file__).resolve().parents[1] / "aim5-candidate"
sys.path.insert(0, str(STUDY))
from scoring import METHODS, total
from verify_results import read, verify


def diagnose(data):
    report = verify(data)
    if report["coverageGaps"]:
        raise ValueError("Incomplete assessments cannot support this comparison")
    rubric = read(STUDY.parent / "luna-sokoban/rubric.json")
    limits = {d["id"]: d["maximum"] for d in rubric["codeQuality"]["dimensions"]}
    results = {}
    for method in METHODS:
        rows = [r for r in data["trials"] if r["method"] == method]
        rows.sort(key=lambda r: r["id"])
        reviews = [r["assessment"] for r in rows]
        requirements = [item for a in reviews for item in a["requirements"]]
        quality = [a["codeQuality"] for a in reviews]
        product = [a["product"] for a in reviews]
        usability = Counter(r["status"] for r in requirements if "-USABILITY-" in r["id"])
        results[method] = {
            "runs": [r["id"] for r in rows],
            "criticalProducts": sum(bool(a["criticalFailures"]) for a in reviews),
            "usability": dict(usability),
            "minutesPerPhase": [round(median(r[k] for r in rows) / 60, 1)
                                for k in ("phase1", "phase2")],
            "productMedians": {key: median(p[key]["points"] for p in product) for key in product[0]},
            "codeMedians": {key: median(q[key]["points"] for q in quality) for key in limits},
            "designPlusMaintenance": [
                q["CQ-DESIGN"]["points"] + q["CQ-MAINTAINABILITY"]["points"] for q in quality
            ],
        }
        if method == "candidate":
            # Change exactly one subscore per product, then take the median.
            # No adjusted score enters the original assessment or decision.
            perfect_tests = [total(q) - q["CQ-TESTS"]["points"] + limits["CQ-TESTS"] for q in quality]
            results[method]["onlyTestsMaximized"] = dict(perRun=perfect_tests, median=median(perfect_tests))
            counts = {rid: Counter(r["status"] for r in requirements if r["id"] == rid)
                      for rid in sorted({r["id"] for r in requirements})}
            results[method]["neverPassed"] = {k: dict(v) for k, v in counts.items() if not v["pass"]}
    return results


if __name__ == "__main__":
    result = diagnose(read(STUDY / "results-2026-12-13.json"))
    print(json.dumps(result, indent=2))
