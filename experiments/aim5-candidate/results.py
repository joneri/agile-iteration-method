"""Join only locked anonymous results. Excludes product contents and raw session logs."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from campaign import (BUILDER, EFFORT, HERE, JUDGE, OUT, PILOT, STUDY, check, pilot, read,
                      require, sha, verified)
from reviews import CONTROL, RECEIPTS, pair, rules
from scoring import summary, total
from validate import validate


def routes(base):
    observed = []
    for stage in ("phase1", "phase2"):
        for line in (base / stage / "events.jsonl").open(errors="replace"):
            try:
                event = json.loads(line)
            except ValueError:
                continue
            item = event.get("item", {})
            if event.get("type") == "item.completed" and "aim_route.py" in item.get("command", ""):
                for output in item.get("aggregated_output", "").splitlines():
                    try:
                        obj = json.loads(output)
                    except ValueError:
                        continue
                    if isinstance(obj, dict) and obj.get("route"):
                        observed.append(dict(stage=stage, route=obj["route"]))
    return observed


def main():
    m = check()
    config = rules()
    require(len(m["reviews"]) == 15 and len(set(m["reviews"].values())) == 15, "Invalid map")
    require(all((RECEIPTS / ident / "locked.json").is_file() for ident in m["reviews"]),
            "Wait for all 15 independent reviews before joining method labels")
    rubric = read(CONTROL / "input/rubric.json")
    trials = {t["id"]: t for t in read(PILOT / "assignments.json") + m["trials"]}
    rows, builders, judges = [], set(), set()
    for sample, ident in m["reviews"].items():
        t = trials[ident]
        base = RECEIPTS / sample
        lock = read(base / "locked.json")
        dispatched = read(base / "dispatch.json")
        require(lock["dispatch"] == sha(base / "dispatch.json") and dispatched["rules"] == sha(CONTROL / "rules.json")
                and dispatched["sample"] == sample and lock["evidence"] == pilot.inventory(base / "workspace/evidence"),
                "Review artifacts changed")
        paths = pair(m, sample)
        require(dispatched["snapshots"] == {k:sha(path.parent / "manifest.json") for k,path in paths.items()},
                "Source changed after review")
        audit = lock["session"]
        require(audit["model"] == config["model"] == JUDGE and audit["effort"] == EFFORT, "Judge model drift")
        judges.add(audit["id"])
        candidate = t["method"] == "candidate"
        run = (OUT if candidate else PILOT) / "runs" / ident
        first, final = [read(run / s / "execution.json") for s in ("phase1", "phase2")]
        require(first["threadId"] == final["threadId"] and all(verified(x, BUILDER) for x in (first, final)),
                "Builder or resume not verified")
        sessions = {s["session"] for s in final["audit"]["sessions"]}
        require(not sessions.intersection(builders), "A builder was reused")
        builders.update(sessions)
        record = {}
        if lock["assessment"]:
            require(lock["assessment"] == sha(base / "assessment.json") == sha(base / "workspace/assessment.json"),
                    "Assessment changed")
            record = read(base / "assessment.json")
            validate(record, rubric)
            pilot.score_validate(record, rubric, "phase2")
        scores = record.get("codeQuality", {})
        rows.append(dict(id=ident, repeat=t["repeat"], method=t["method"], sample=sample, judge=audit["id"],
                         judgeSeconds=audit["seconds"], judgeTokens=(audit["tokens"] or {}).get("total_tokens"),
                         judgeReceipt=sha(base / "locked.json"), assessmentSha256=lock["assessment"],
                         product=total(record.get("product", {})), code=total(scores),
                         codeDimensions={k: v["points"] for k, v in scores.items()},
                         coverage=dict(Counter(r["status"] for r in record.get("requirements", []))),
                         gaps=[r for r in record.get("requirements", []) if r["status"] != "pass"],
                         limitations=record.get("limitations", []), criticalFailures=record.get("criticalFailures", []),
                         builderSessions=len(sessions), routes=routes(run) if candidate else [],
                         seconds=first["seconds"] + final["seconds"], phase1=first["seconds"], phase2=final["seconds"],
                         timedOut=first["timedOut"] or final["timedOut"],
                         tokens=(final["audit"]["allAgentTokens"] or {}).get("total_tokens"), issues=lock["issues"]))
    require(not judges.intersection(builders), "A judge participated in construction")
    rows.sort(key=lambda t: t["id"])
    report = dict(pilotManifest=STUDY, manifest=sha(OUT / "manifest.json"),
                  candidatePackage=m["package"]["manifest.json"], judgeRules=sha(CONTROL / "rules.json"),
                  builder=BUILDER, judge=JUDGE, effort=EFFORT, phase="phase2", trials=rows, **summary(rows))
    pilot.save(OUT / "comparison.json", report)
    print(json.dumps({k:report[k] for k in ("leaders", "coverageGaps", "releaseConditionMet")}))
    for key, group in report["groups"].items():
        print(key, *(group[k]["median"] for k in ("product", "code", "seconds")), group["critical"], group["coverage"])


if __name__ == "__main__":
    main()
