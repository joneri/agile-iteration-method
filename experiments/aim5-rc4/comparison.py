"""Recompute the launch decision offline from the frozen assessments."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "aim5-rc2"))
from compare import (HISTORICAL, RUBRIC, RESULTS as RC2_RESULTS, compare as verify_rc2,
                     digest, middle, portable_hash, read, require, summarize, validate)
from verify_results import verify as verify_rc1

RULE = HERE / "protocol.json"
RESULTS = HERE / "results-2026-12-13.json"
RC3_RESULTS = HERE.parent / "aim5-rc3" / RESULTS.name
MANIFEST = "140f783b5dca58c8f2d0cde6901a23bc418d8849bfb7d60146eaa4c38792af89"
JUDGE_RULES = "03dd88d24fa6965694549d653242cb463997ab29fd02bc0138013337302d8dce"
SAMPLES = {"run-20": "sample-3076", "run-21": "sample-9735", "run-22": "sample-5614"}
METHODS = ("pocock", "superpowers", "bare", "aim", "candidate", "rc2", "rc4")


def baselines():
    spec = read(RULE)
    require(spec["historicalResults"] == digest(HISTORICAL.read_bytes()), "Baseline changed")
    for path in (RC2_RESULTS, RC3_RESULTS):
        require(spec["otherResults"][path.parent.name] == digest(path.read_bytes()), "History changed")
    old, rc2, rc3 = map(read, (HISTORICAL, RC2_RESULTS, RC3_RESULTS))
    verify_rc1(old)
    require(rc2["comparison"] == verify_rc2(rc2), "RC2 comparison changed")
    for report in (old, rc2, rc3):
        require(all(report[key] == spec[key] for key in ("builder", "judge", "effort")),
                "Different historical model")
    # RC3 is a single exploratory product, outside the median ranking.
    return old["trials"] + rc2["trials"]


def decision(groups):
    require(set(groups) == set(METHODS), "Wrong comparison groups")
    incomplete = [i for group in groups.values() for i in group["incomplete"]]
    leads = {}
    for axis in ("product", "code"):
        scores = {name: g["metrics"][axis]["median"] for name, g in groups.items()}
        leads[axis] = [] if None in scores.values() else [
            name for name, value in scores.items() if value == max(scores.values())]
    win = (not incomplete and groups["rc4"]["criticalProducts"] == 0
           and all(winners == ["rc4"] for winners in leads.values()))
    return dict(leaders=leads, coverageGaps=incomplete, releaseConditionMet=win)


def stats(rows):
    missing = [row for row in rows if row["assessment"] is None]
    if not missing:
        group = summarize(rows)
    else:
        require(all(r["issues"] for r in missing), "Unexplained missing review")
        group = dict(incomplete=[r["id"] for r in missing], criticalProducts=None,
                     metrics={axis: dict(median=None) for axis in ("product", "code", "seconds", "tokens")})
    group["judgeSeconds"] = middle([r["judgeSeconds"] for r in rows])
    return group


def comparison(data):
    spec = read(RULE)
    require(spec["newBuilds"] == 3 and data["protocol"] == digest(RULE.read_bytes())
            and data["rubric"] == digest(RUBRIC.read_bytes()), "Wrong protocol or rubric")
    require(data["manifest"] == MANIFEST and data["judgeRules"] == JUDGE_RULES, "Assignment changed")
    for field in ("builder", "judge", "effort", "candidatePackage", "historicalResults"):
        require(spec[field] == data[field], f"Wrong {field}")
    fresh = data["trials"]
    require(len(fresh) == 3 and {t["id"]: t["sample"] for t in fresh} == SAMPLES
            and all(t["method"] == "rc4" and t["repeat"] == int(t["id"][-2:]) - 19 for t in fresh),
            "Wrong trial allocation")
    rows = baselines() + fresh
    for field in ("id", "sample", "judge"):
        require(len(set(r[field] for r in rows if r[field])) == 21, f"Missing or reused {field}")
    rubric = read(RUBRIC)
    for row in fresh:
        record = row["assessment"]
        if record is not None:
            validate(record, rubric)
            require(portable_hash(record) == row["portableSha256"], "Changed assessment")
    groups = {name: stats([r for r in rows if r["method"] == name]) for name in METHODS}
    return dict(groups=groups, **decision(groups))


if __name__ == "__main__":
    report = read(RESULTS)
    require(report["comparison"] == comparison(report), "Changed comparison")
    print(json.dumps({k: v for k, v in report["comparison"].items() if k != "groups"}, indent=2))
