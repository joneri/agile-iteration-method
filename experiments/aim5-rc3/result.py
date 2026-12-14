"""Verify the single exported review offline. Use --archive to check local raw receipts too."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "aim5-rc2"))
from compare import read, require, digest, portable_hash, total, validate, RUBRIC

SPEC = HERE / "protocol.json"
RESULTS = HERE / "results-2026-12-13.json"
PREVIOUS = HERE.parent / "aim5-rc2/results-2026-12-13.json"
MANIFEST = "7d3adbcee4dd9aaf5387e20bf7590dc8437c48817937a7a23d31115589509df6"
RULES = "9e1ea762535c6c9e28f61ec7005a763658b68031d47e4e29ebdd4de42b1b334f"


def sha(path):
    return digest(path.read_bytes())


def summarize(report):
    spec = read(SPEC)
    require(spec["newBuilds"] == 1 and len(report["trials"]) == 1, "Only one trial permitted")
    require(report["manifest"] == MANIFEST and report["judgeRules"] == RULES, "Assignment changed")
    require(report["protocol"] == sha(SPEC) and report["rubric"] == sha(RUBRIC), "Procedure changed")
    require(report["historicalResults"] == spec["historicalResults"] == sha(PREVIOUS), "History changed")
    for key in ("builder", "judge", "effort", "candidatePackage"):
        require(spec[key] == report[key], f"Wrong {key}")
    trial, = report["trials"]
    require((trial["id"], trial["method"], trial["sample"]) == ("run-19", "rc3", "sample-4337"),
            "Unexpected product or judge assignment")
    record = trial["assessment"]
    if record is None:
        require(bool(trial["issues"]), "Missing assessment must have a reason")
        return dict(product=None, code=None, coverage={}, criticalFailures=None, complete=False)
    require(portable_hash(record) == trial["portableSha256"], "Assessment differs from export")
    validate(record, read(RUBRIC))
    coverage = dict(Counter(item["status"] for item in record["requirements"]))
    product, code = total(record["product"]), total(record["codeQuality"])
    complete = (not trial["issues"] and sum(coverage.values()) == 37 and
                not coverage.get("not_observed") and product is not None and code is not None)
    return dict(product=product, code=code, criticalFailures=len(record["criticalFailures"]),
                complete=complete, coverage=coverage, buildSeconds=trial["phase1"] + trial["phase2"],
                judgeSeconds=trial["judgeSeconds"], tokens=trial["tokens"],
                dimensions={key: item["points"] for group in ("product", "codeQuality")
                            for key, item in record[group].items()})


def collect():
    from single import check, reviews, OUT, BUILDER, JUDGE, EFFORT, runner, pilot
    from results import routes
    from trace_audit import browser_activity

    manifest = check()
    trial, = manifest["trials"]
    sample, = manifest["reviews"]
    run = OUT / "runs" / trial["id"]
    result = read(run / "result.json")
    require(read(run / "started.json")["manifest"] == sha(OUT / "manifest.json"), "Changed assignment")
    first, final = result["phase1"], result["phase2"]
    require(result["verified"] and first["threadId"] == final["threadId"], "Continuation mismatch")
    builders = set()
    for stage in ("phase1", "phase2"):
        execution = read(run / stage / "execution.json")
        require(result[stage] == execution and runner.verified(execution, BUILDER), "Invalid builder")
        builders.update(session["session"] for session in execution["audit"]["sessions"])
    require(builders and None not in builders, "Missing builder identity")
    base = reviews.RECEIPTS / sample
    lock, dispatch = read(base / "locked.json"), read(base / "dispatch.json")
    session = lock["session"]
    require(session["id"] not in builders and session["model"] == JUDGE and
            session["effort"] == EFFORT, "Judge identity mismatch")
    require(lock["dispatch"] == sha(base / "dispatch.json") and dispatch["sample"] == sample and
            dispatch["rules"] == sha(reviews.CONTROL / "rules.json"), "Dispatch changed")
    paths = reviews.pair(manifest, sample)
    require(dispatch["snapshots"] == {k: sha(v.parent / "manifest.json") for k, v in paths.items()},
            "Wrong snapshot pair")
    evidence = base / "workspace/evidence"
    require(lock["evidence"] == pilot.inventory(evidence), "Review evidence changed")
    traces = browser_activity(evidence)
    issues = list(lock["issues"])
    for key in ("desktopContexts", "mobileContexts", "tapCalls", "contextsWithRepeatedLocalOrigin"):
        if not traces[key]:
            issues.append("Unconfirmed browser activity for " + key)
    assessment = None
    if lock["assessment"]:
        require(lock["assessment"] == sha(base / "assessment.json") == sha(base / "workspace/assessment.json"),
                "Review changed")
        assessment = read(base / "assessment.json")
        pilot.score_validate(assessment, read(RUBRIC), "phase2")
    row = dict(id=trial["id"], method=trial["method"], sample=sample, routes=routes(run),
               phase1=first["seconds"], phase2=final["seconds"], builderSessions=len(builders),
               timedOut=first["timedOut"] or final["timedOut"],
               tokens=(final["audit"]["allAgentTokens"] or {}).get("total_tokens"),
               judgeSeconds=session["seconds"], judgeTokens=(session["tokens"] or {}).get("total_tokens"),
               judgeReceipt=sha(base / "locked.json"), assessmentSha256=lock["assessment"],
               snapshots=dispatch["snapshots"], issues=issues, browser=traces,
               assessment=assessment, portableSha256=portable_hash(assessment))
    report = dict(protocol=sha(SPEC), manifest=sha(OUT / "manifest.json"),
                  historicalResults=manifest["historicalResults"], candidatePackage=manifest["package"]["manifest.json"],
                  judgeRules=sha(reviews.CONTROL / "rules.json"), rubric=reviews.rules()["input"]["rubric.json"],
                  builder=BUILDER, judge=JUDGE, effort=EFFORT, trials=[row])
    report["summary"] = summarize(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", action="store_true", help="Verify original raw files and export once")
    if parser.parse_args().archive:
        report = collect()
        if RESULTS.exists():
            require(read(RESULTS) == report, "Local evidence differs from the existing result")
        else:
            with RESULTS.open("x", encoding="utf-8") as file:
                json.dump(report, file, ensure_ascii=False, indent=2)
                file.write("\n")
    data = read(RESULTS)
    computed = summarize(data)
    require(computed == data["summary"], "Single-product totals changed")
    print(json.dumps(computed, ensure_ascii=False, indent=2))
