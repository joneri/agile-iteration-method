"""Verify local receipts and export only the new assessments and comparison."""
from __future__ import annotations

from round_rc4 import (HERE, OUT, RULE, OLD_HASH, BUILDER, JUDGE, EFFORT,
                       check, pilot, read, require, reviews, runner, sha)
from comparison import comparison, digest, portable_hash, RESULTS
from results import routes
from trace_audit import browser_activity
from validate import validate


def collect():
    manifest = check()
    control = reviews.CONTROL
    receipts = reviews.RECEIPTS
    require(all((receipts / s / "locked.json").is_file() for s in manifest["reviews"]),
            "All three reviews must be locked before joining")
    config = reviews.rules()
    rubric = read(control / "input/rubric.json")
    rows, builders, judges = [], set(), set()
    prior = HERE.parents[1] / "output" / "aim5-rc3-single-2026-12-13" / "judging" / "sample-4337"
    earlier_judge = read(prior / "locked.json")["session"]["id"]
    for sample, ident in manifest["reviews"].items():
        base = receipts / sample
        lock = read(base / "locked.json")
        dispatched = read(base / "dispatch.json")
        require(lock["dispatch"] == sha(base / "dispatch.json") and
                dispatched["rules"] == sha(control / "rules.json") and dispatched["sample"] == sample,
                "Invalid dispatch")
        require(lock["evidence"] == pilot.inventory(base / "workspace/evidence"), "Review evidence changed")
        paths = reviews.pair(manifest, sample)
        require(dispatched["snapshots"] == {k: sha(path.parent / "manifest.json") for k, path in paths.items()},
                "Wrong source pair")
        audit = lock["session"]
        require(audit["model"] == config["model"] == JUDGE and audit["effort"] == EFFORT,
                "Judge model drift")
        require(audit["id"] != earlier_judge and audit["id"] not in judges, "Judge reused")
        judges.add(audit["id"])
        trial = next(t for t in manifest["trials"] if t["id"] == ident)
        run = OUT / "runs" / ident
        result = read(run / "result.json")
        require(read(run / "started.json")["manifest"] == sha(OUT / "manifest.json"), "Changed assignment")
        for stage in ("phase1", "phase2"):
            execution = read(run / stage / "execution.json")
            require(execution == result[stage] and runner.verified(execution, BUILDER), "Invalid builder")
        first, final = result["phase1"], result["phase2"]
        require(first["threadId"] == final["threadId"] and result["verified"], "Unverified continuation")
        sessions = {s["session"] for phase in (first, final) for s in phase["audit"]["sessions"]}
        require(None not in sessions and not builders.intersection(sessions), "Reused or missing builder")
        builders.update(sessions)
        assessment = None
        if lock["assessment"]:
            require(lock["assessment"] == sha(base / "assessment.json") == sha(base / "workspace/assessment.json"),
                    "Assessment changed")
            assessment = read(base / "assessment.json")
            validate(assessment, rubric)
            pilot.score_validate(assessment, rubric, "phase2")
        traces = browser_activity(base / "workspace/evidence")
        issues = list(lock["issues"])
        for key in ("desktopContexts", "mobileContexts", "tapCalls", "contextsWithRepeatedLocalOrigin"):
            if not traces[key]:
                issues.append("Unconfirmed browser activity for " + key)
        rows.append(dict(id=ident, repeat=trial["repeat"], method="rc4", sample=sample,
                         judge=digest(audit["id"].encode()), judgeSeconds=audit["seconds"],
                         judgeTokens=(audit["tokens"] or {}).get("total_tokens"),
                         judgeReceipt=sha(base / "locked.json"), assessmentSha256=lock["assessment"],
                         builderSessions=len(sessions), routes=routes(run),
                         phase1=first["seconds"], phase2=final["seconds"],
                         timedOut=first["timedOut"] or final["timedOut"],
                         tokens=(final["audit"]["allAgentTokens"] or {}).get("total_tokens"),
                         issues=issues, browser=traces, assessment=assessment,
                         portableSha256=portable_hash(assessment)))
    require(not judges.intersection(builders), "A judge participated in construction")
    data = dict(protocol=sha(RULE), historicalResults=OLD_HASH, manifest=sha(OUT / "manifest.json"),
                candidatePackage=manifest["package"]["manifest.json"],
                judgeRules=sha(control / "rules.json"), rubric=config["input"]["rubric.json"],
                builder=BUILDER, judge=JUDGE, effort=EFFORT,
                trials=sorted(rows, key=lambda row: row["id"]))
    data["comparison"] = comparison(data)
    return data


if __name__ == "__main__":
    require(read(OUT / "comparison-lock.json") == {s: sha(HERE / s) for s in ("comparison.py", "export_rc4.py")},
            "Comparison code changed")
    report = collect()
    if RESULTS.exists():
        require(report == read(RESULTS), "Export changed")
    else:
        pilot.save(RESULTS, report)
    print("Verified local receipts and portable comparison")
