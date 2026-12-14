"""Recompute three AIM cohorts offline, using the original Astra reviews unchanged."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
RC1 = HERE.parent / "aim5-candidate"
sys.path.insert(0, str(RC1))
from scoring import total
from validate import validate

HISTORICAL = RC1 / "results-2026-12-13.json"
PROTOCOL = HERE / "protocol.json"
RESULTS = HERE / "results-2026-12-13.json"
RUBRIC = HERE.parent / "luna-sokoban/rubric.json"
COHORTS = {"4.9": ("run-03", "run-07", "run-10"),
           "RC1": ("run-13", "run-14", "run-15"),
           "RC2": ("run-16", "run-17", "run-18")}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def portable_hash(record):
    return digest((json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode())


def middle(values):
    return median(values) if len(values) == 3 and None not in values else None


def summarize(rows):
    records = [r["assessment"] for r in rows]
    checks = [item for a in records for item in a["requirements"]]
    incomplete = [r["id"] for r in rows if r["issues"] or
                  any(item["status"] == "not_observed" for item in r["assessment"]["requirements"]) or
                  any(total(r["assessment"][k]) is None for k in ("product", "codeQuality"))]
    metrics = {
        "product": [total(a["product"]) for a in records],
        "code": [total(a["codeQuality"]) for a in records],
        "seconds": [r["phase1"] + r["phase2"] for r in rows],
        "tokens": [r["tokens"] for r in rows],
    }
    groups = {"usability": [r for r in checks if "-USABILITY-" in r["id"]]}
    for key in ("P2-REPLAY-4", "P2-REPLAY-7", "P2-REGRESSION-6"):
        groups[key] = [r for r in checks if r["id"] == key]
    return {
        "ids": [r["id"] for r in rows], "incomplete": incomplete,
        "metrics": {k: {"values": v, "median": middle(v)} for k, v in metrics.items()},
        "dimensions": {key: middle([a[k][key]["points"] for a in records])
                       for k in ("product", "codeQuality") for key in records[0][k]},
        "criticalProducts": sum(bool(a["criticalFailures"]) for a in records),
        "criticalFlags": sum(len(a["criticalFailures"]) for a in records),
        "coverage": dict(Counter(r["status"] for r in checks)),
        "focus": {k: dict(Counter(r["status"] for r in vals)) for k, vals in groups.items()},
    }


def compare(data):
    spec = read(PROTOCOL)
    require(digest(HISTORICAL.read_bytes()) == spec["historicalResults"] == data["historicalResults"],
            "Historical results changed")
    old = read(HISTORICAL)
    require(digest(PROTOCOL.read_bytes()) == data["protocol"] and
            digest(RUBRIC.read_bytes()) == data["rubric"], "Comparison protocol or rubric changed")
    for field in ("builder", "judge", "effort"):
        require(spec[field] == data[field] == old[field], "Model or effort mismatch")
    require(data["candidatePackage"] != old["candidatePackage"], "Unexpected RC1 repeat")
    previous = [r for r in old["trials"] if r["method"] in ("aim", "candidate")]
    fresh = data["trials"]
    require(len(fresh) == 3 and all(r["method"] == "rc2" for r in fresh), "Expected only three RC2 trials")
    require(len({t["judge"] for t in old["trials"] + fresh if t["judge"]}) == len(old["trials"]) + 3,
            "Missing or reused judge")
    require(len({t["sample"] for t in fresh}) == 3, "Duplicate sample")
    rows = {r["id"]: r for r in previous + fresh}
    require(len(previous) == 6 and set(rows) == set().union(*COHORTS.values()), "Missing or duplicate run")
    rubric = read(RUBRIC)
    for r in fresh:
        validate(r["assessment"], rubric)
        require(portable_hash(r["assessment"]) == r["portableSha256"], "Assessment differs from export")
    comparison = {}
    for key, ids in COHORTS.items():
        cohort = [rows[run] for run in ids]
        require(sorted(r["repeat"] for r in cohort) == [1, 2, 3], "Missing assigned repeat")
        comparison[key] = summarize(cohort)
    return comparison


if __name__ == "__main__":
    data = read(RESULTS)
    result = compare(data)
    require(result == data["comparison"], "Reported statistics differ")
    for name, group in result.items():
        print(name, {k: v["median"] for k, v in group["metrics"].items()},
              "critical products", group["criticalProducts"], "coverage", group["coverage"],
              "incomplete", group["incomplete"])
