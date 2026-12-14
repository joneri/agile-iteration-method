"""Exercise the shipped services on frozen project inputs. No build or agent calls."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from audit import ROOT, RUNS, cli, read_evidence
from aim_evaluation_guard import AdmissionError, check
from aim_ui import build_board


def engineering(root, *args, **kwargs):
    return cli(root, "aim_engineering.py", *args, **kwargs)


def require(ok, label):
    if not ok:
        raise ValueError(f"Unexpected result for {label}")


def check_learning(tmp, proof, first, second):
    # All writes, including the registry, are confined to the disposable directory.
    for ref in proof["sources"]:
        payload = read_evidence(first, ref["path"])
        target = tmp / ref["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    (tmp / "observed.json").write_text(json.dumps(proof))
    ref = engineering(tmp, "fingerprint", "observed.json")["files"][0]
    evidence = ["--evidence", ref["path"], "--evidence-sha256", ref["sha256"]]
    lesson = dict(title="Review changed sources", context="Follow-up after a separate review",
                  problem="A later change can invalidate earlier review evidence",
                  action="Compare the source fingerprints before relying on an earlier review",
                  check="Verify that edits trigger a new review", terms=["changed sources"],
                  topics=["review"], phases=["planning"], technologies=[])
    engineering(tmp, "learning", "init")
    record = engineering(tmp, "learning", "share", *evidence, data=json.dumps(lesson).encode())["record"]
    key = ["--lesson-id", record["id"]]
    query = ["--text", "changed sources"]
    require(engineering(tmp, "learning", "recall", *query)["lessons"], "recall")
    for args in ([], ["--managed"]):
        hits = cli(tmp, "aim_route.py", *query, *args)["advice"]["lessons"]
        require([h["id"] for h in hits] == [record["id"]], "learning on both routes")
    engineering(tmp, "learning", "withdraw", *key, *evidence, "--expected-revision", "1",
                "--reason", "End of isolated verification")
    require(not engineering(tmp, "learning", "recall", *query)["lessons"], "withdrawal")
    for ref in proof["sources"]:
        (tmp / ref["path"]).write_bytes(read_evidence(second, ref["path"]))
    rejection = engineering(tmp, "learning", "share", *evidence, data=json.dumps(lesson).encode(), codes=(2,))
    require("stale" in rejection["error"], "rejection of stale evidence")
    return len(engineering(tmp, "learning", "history", *key)["revisions"])


def check_review(run, tmp):
    first, second = [run / phase / "source" for phase in ("phase1", "phase2")]
    ledger = json.loads((first / ".aim/product-backlog.json").read_bytes())
    delivery, = ledger["deliveries"]
    (tmp / "plan.json").write_text(json.dumps(delivery["executionPlan"]))
    plan = engineering(tmp, "delegation", "plan.json")
    require(plan["valid"], "delegation")
    protocol = hashlib.sha256((ROOT / "experiments/luna-sokoban/protocol.json").read_bytes()).hexdigest()
    for root in (first, second):
        board = build_board(root)
        require(board["source"]["readOnly"] and board["storyBoard"]["valid"], "board")
        require(cli(root, "aim_orchestrate.py", "status")["storeSha256"], "orchestration")
        try:
            check(root, delivery["id"], delivery["scopeSha256"], protocol, "activation")
        except AdmissionError as exc:
            require("do not backfill" in str(exc), "late activation diagnostic")
        else:
            raise ValueError("Archived work was admitted as a fresh evaluation")
        require(cli(root, "aim_stories.py", "graph")["configured"], "graph")
        require(cli(root, "aim_stories.py", "quality")["deliveries"], "quality")
        require(cli(root, "aim_stories.py", "status", "--compact")["storeSha256"], "status")
        action = cli(root, "aim_stories.py", "continuation-context", "--compact")
        require(action["context"]["assignment"]["stage"] == "usable_core", "retry stage")
        require(list(action["advice"]["checks"]) == ["dev"], "writer handoff")
    reviews = [p for p in (first / ".aim").glob("review-*.json")
               if "handoff" in json.loads(p.read_bytes())]
    review, = reviews
    record = json.loads(review.read_bytes())
    args = ["review", str(review.relative_to(first))]
    for ref in record["sources"]:
        args.extend(["--changed", ref["path"]])
    original = engineering(first, *args)
    newer = engineering(second, *args, codes=(1,))
    require(original["eligible"] and not newer["fresh"] and not newer["eligible"], "review freshness")
    return dict(waves=len(plan["waves"]), reviewed=len(record["sources"]),
                stale=len(newer["stalePaths"]), learningRevisions=check_learning(tmp, record, first, second))


def check_timing(run, tmp):
    session = json.loads((run / "phase1/execution.json").read_bytes())["threadId"]
    file, = (run / "home").glob("**/sessions/**/*" + session + "*.jsonl")
    payload = file.read_bytes()
    calls = [(d["timestamp"], d["payload"]) for d in map(json.loads, payload.splitlines())
             if d["type"] == "response_item" and d["payload"].get("type") in (
                 "function_call", "custom_tool_call", "function_call_output", "custom_tool_call_output")]
    trace = engineering(tmp, "trace", "--first-call", calls[0][1]["call_id"],
                        "--last-call", calls[-1][1]["call_id"], data=payload)
    intervals = []
    for (start, call), (end, response) in zip(calls, calls[1:]):
        if ('cmd:"npm test"' in call.get("input", "") and response["type"] == "custom_tool_call_output"
                and call["call_id"] == response["call_id"]):
            intervals.append(dict(id=call["call_id"], start=start, end=end, activity="verification"))
    (tmp / "time.json").write_text(json.dumps(dict(version=1, intervals=intervals)))
    timing = engineering(tmp, "timing", "time.json")
    return dict(toolCalls=trace["toolCalls"], testCallIntervals=timing["intervals"],
                testCallRoundTrip=timing["recordedSeconds"])


def check_hints(output, tmp):
    counts = dict(phases=0, scripts=0, directories=0)
    for series, (_, numbers) in RUNS.items():
        for number in numbers:
            for phase in ("phase1", "phase2"):
                root = output / series / "runs" / f"run-{number:02d}" / phase / "source"
                with tempfile.TemporaryDirectory(dir=tmp) as directory:
                    dest = Path(directory)
                    (dest / "package.json").write_bytes((root / "package.json").read_bytes())
                    for folder in ("test", "tests", "spec"):
                        if (root / folder).is_dir():
                            (dest / folder).mkdir()
                    direct, managed = [cli(dest, "aim_route.py", *flags)["advice"]["testHints"]
                                       for flags in ([], ["--managed"])]
                    require(direct == managed, "test discovery parity")
                    counts["phases"] += 1
                    counts["scripts"] += "package.json#scripts.test" in direct
                    counts["directories"] += any(h.endswith("/") for h in direct)
    return counts


def replay(output):
    run = output / "aim5-rc3-single-2026-12-13/runs/run-19"
    earlier = output / "luna-sokoban-2026-12-12-final/runs/run-03"
    require(engineering(ROOT, "profiles")["valid"], "AIM profiles")
    require(engineering(ROOT, "localities")["valid"], "AIM localities")
    focus = engineering(ROOT, "focus", "--file", "scripts/aim_quality/knowledge.py")
    require("tests/test_aim_service_activation.py" in focus["tests"], "test selection")
    require(engineering(ROOT, "check", "docs/features/evidence/engineering-knowledge.json")["fresh"], "claims")
    skills = engineering(ROOT, "skills", "--requirements", "experiments/luna-sokoban/brief.md")
    rules = engineering(ROOT, "knowledge", "--locality", "ui")
    patterns = engineering(ROOT, "pitfalls", "--concern", "persistent-state", "--concern", "method-evaluation")
    lines = engineering(run / "phase2/source", "long-lines", "public/app.js")
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work).resolve()
        return dict(native=check_review(earlier, tmp), timing=check_timing(run, tmp),
                    testHints=check_hints(output, tmp), rules=len(rules["rules"]),
                    pitfalls=len(patterns["patterns"]), longest=lines["files"][0]["longest"][0],
                    rolesWithCandidates=sum(bool(role["candidates"]) for role in skills["roles"].values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    print(json.dumps(replay(parser.parse_args().archive.resolve()), indent=2))
