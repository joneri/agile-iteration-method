"""One offline browser environment per blind Astra judge. No historical writes."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

from campaign import (HERE, OUT, PILOT, BUILDER, JUDGE, EFFORT, check, pilot, read, require,
                      sha, original, verified)
from validate import validate

CONTROL = OUT / "review-control"
TOOLS = ("judge.md", "browser.cjs", "validate.py", "reviews.py")
RECEIPTS = OUT / "judging"
SECONDS = 900


def freeze_rules():
    m = check()
    inputs = CONTROL / "input"
    pilot.stage_inputs(PILOT / "control", inputs, "phase2")
    shutil.copy2(PILOT / "control/oracle.py", inputs)
    for name in TOOLS:
        shutil.copy2(HERE / name, CONTROL if name == "reviews.py" else inputs)
    pilot.save(CONTROL / "rules.json", dict(
        manifest=sha(OUT / "manifest.json"), model=JUDGE, effort=EFFORT,
        scopes=list(m["reviews"]), seconds=SECONDS, stage="phase2", image=m["image"],
        execution="One fresh no-history Codex review session per pair. Tool access by instruction "
                  "only via docker exec inside its own offline container. Exact browser image from pilot. "
                  "No host credentials mounted. No rejudging, no score repairs, missing stays unknown.",
        controller=sha(HERE / "reviews.py"), input=pilot.inventory(inputs)))
    print("Review rules", sha(CONTROL / "rules.json"))


def rules():
    data = read(CONTROL / "rules.json")
    require(data["manifest"] == sha(OUT / "manifest.json") and data["controller"] == sha(Path(__file__)),
            "Review setup changed")
    require(data["input"] == pilot.inventory(CONTROL / "input") and
            data["input"]["validate.py"] == sha(HERE / "validate.py"), "Review materials changed")
    return data


def pair(m, sample):
    ident = m["reviews"][sample]
    for root, trials in ((PILOT, read(PILOT / "assignments.json")), (OUT, m["trials"])):
        for t in trials:
            if t["id"] == ident:
                if root == OUT:
                    result = read(root / "runs" / ident / "result.json")
                    for stage in ("phase1", "phase2"):
                        require(result["files"][stage] == sha(root / "runs" / ident / stage / "source-manifest.json"),
                                "Snapshot manifest changed")
                return {stage: pilot.anchored_source(root, t, stage) for stage in ("phase1", "phase2")}
    raise ValueError("Invalid sample")


def start(sample, parent):
    m = check()
    active = rules()
    require(active["scopes"] == list(m["reviews"]) and sample in m["reviews"], "Unknown review")
    for trial in m["trials"]:
        result = read(OUT / "runs" / trial["id"] / "result.json")
        require(result.get("verified") and all(verified(result[k], BUILDER) for k in ("phase1", "phase2")),
                "All builds must be frozen before judging")
    paths = pair(m, sample)
    base = RECEIPTS / sample
    base.mkdir(exist_ok=False, parents=True)
    workspace = base / "workspace"
    workspace.mkdir()
    (workspace / "evidence").mkdir()
    container = "blind-" + sample
    cmd = ["docker", "run", "--detach", "--name", container, "--network", "none", "--cap-drop", "ALL",
           "--security-opt", "no-new-privileges", "--cpus", "2", "--memory", "2g", "--pids-limit", "512",
           "--mount", f"type=bind,src={workspace},dst=/workspace"]
    for directory, target in [(CONTROL / "input", "/input"), (paths["phase1"], "/baseline"),
                              (paths["phase2"], "/candidate")]:
        cmd += ["--mount", f"type=bind,src={directory},dst={target},readonly"]
    cid = pilot.command(cmd + [active["image"], "sleep", str(SECONDS + 45)])
    try:
        verify_mounts = """import json,hashlib,pathlib
def manifest(name):
    p=pathlib.Path(name)
    return {f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in p.rglob('*') if f.is_file()}
print(json.dumps([manifest(d) for d in ('/input','/baseline','/candidate')]))"""
        actual = json.loads(pilot.command(["docker", "exec", cid, "python3", "-c", verify_mounts]))
        require(actual == [active["input"], pilot.inventory(paths["phase1"]), pilot.inventory(paths["phase2"])],
                "Mismatched mounted source")
        pilot.save(base / "dispatch.json", dict(container=container, cid=cid, parent=parent,
            sample=sample, model=JUDGE, effort=EFFORT, rules=sha(CONTROL / "rules.json"),
            snapshots={k:sha(path.parent / "manifest.json") for k,path in paths.items()}, prepared=time.time()))
        print(container, "ready", flush=True)
    except BaseException:
        subprocess.run(["docker", "rm", "-f", cid], check=False)
        raise


def audit_session(dispatch):
    # Only use the direct child assigned this anonymous sample. Persist no raw session history.
    root = Path.home() / ".codex/sessions"
    scope = "/root/" + dispatch["sample"].replace("-", "_")
    matches = []
    for path in root.glob("20??/??/??/*.jsonl"):
        if path.stat().st_mtime < dispatch["prepared"] - 5:
            continue
        with path.open() as stream:
            first = stream.readline()
            if scope not in first:
                continue
            meta = json.loads(first)["payload"]
            source = meta.get("source", {})
            if not isinstance(source, dict):
                continue
            origin = source.get("subagent", {}).get("thread_spawn", {})
            if origin.get("parent_thread_id") != dispatch["parent"] or origin.get("agent_path") != scope:
                continue
            rows = [json.loads(line) for line in stream if line.endswith("\n")]
            matches.append((meta["id"], rows))
    require(len(matches) == 1, f"Expected a single new judge, observed {len(matches)}")
    identifier, rows = matches[0]
    turns = [r["payload"] for r in rows if r["type"] == "turn_context"]
    require(turns and all(r.get("model") == JUDGE and r.get("effort") == EFFORT for r in turns),
            "Wrong or unverifiable judge")
    events = [r["payload"] for r in rows if r["type"] == "event_msg"]
    complete = [e for e in events if e["type"] == "task_complete"]
    require(len(complete) == 1, "Review task missing or repeated")
    counts = [e["info"]["total_token_usage"] for e in events if e["type"] == "token_count" and e.get("info")]
    tool_calls = [r["payload"] for r in rows if r["type"] == "response_item" and
                  r["payload"].get("type") in ("custom_tool_call","function_call")]
    calls = [r.get("input", r.get("arguments", "")) for r in tool_calls]
    require(any(dispatch["container"] in call for call in calls), "No observed use of the assigned container")
    return dict(id=identifier, model=JUDGE, effort=EFFORT, seconds=complete[0]["duration_ms"] / 1000,
                started=complete[0]["started_at"], completed=complete[0]["completed_at"],
                calls=len(calls), tokens=counts[-1] if counts else None)


def lock(sample):
    base = RECEIPTS / sample
    require(not (base / "locked.json").exists(), "Already locked")
    dispatch = read(base / "dispatch.json")
    require(dispatch["rules"] == sha(CONTROL / "rules.json"), "Review rules changed")
    metadata = audit_session(dispatch)
    subprocess.run(["docker", "rm", "-f", dispatch["cid"]], stdout=subprocess.DEVNULL, check=True)
    paths = pair(check(), sample)
    require(dispatch["snapshots"] == {k:sha(path.parent / "manifest.json") for k,path in paths.items()},
            "Original or anonymous snapshot changed")
    workspace = base / "workspace"
    assessment = workspace / "assessment.json"
    reasons = []
    try:
        require(stat.S_ISREG(assessment.lstat().st_mode) and assessment.stat().st_size <= 1_000_000,
                "Invalid submission")
        require(metadata["started"] >= dispatch["prepared"] - 2 and
                assessment.stat().st_mtime <= metadata["started"] + SECONDS + 1, "Submission outside review time")
        result = read(assessment)
        rubric = read(CONTROL / "input/rubric.json")
        validate(result, rubric)
        pilot.score_validate(result, rubric, "phase2")
        shutil.copyfile(assessment, base / "assessment.json")
    except (OSError, ValueError, TypeError, KeyError) as error:
        reasons.append(str(error)[:160])
    evidence = pilot.inventory(workspace / "evidence")
    if not any(path.endswith(".zip") for path in evidence):
        reasons.append("Missing browser trace")
    pilot.save(base / "locked.json", dict(
        dispatch=sha(base / "dispatch.json"), session=metadata, evidence=evidence, issues=reasons,
        assessment=sha(base / "assessment.json") if (base / "assessment.json").exists() else None))
    print(sample, JUDGE, "locked", len(evidence), "evidence files", reasons, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "start", "lock"))
    parser.add_argument("sample", nargs="?")
    parser.add_argument("--parent")
    args = parser.parse_args()
    if args.action == "freeze":
        freeze_rules()
    elif args.action == "start":
        require(args.parent, "Supply the current parent thread")
        start(args.sample, args.parent)
    else:
        lock(args.sample)
