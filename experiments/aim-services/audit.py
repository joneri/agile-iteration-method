"""Read-only aggregate checks for explicit projects and the frozen AIM trial archive.

Run from the AIM source root. Never run commands from a trace or a target project.
No names, paths, skill text, lesson text or raw events appear in the report.
"""
from collections import Counter
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "skills/agile-iteration-method/scripts"
sys.path.insert(0, str(ROOT / "scripts"))
from aim_quality.files import read_evidence
from aim_quality.localities import check_localities
from aim_quality.profiles import check_profiles, read_roles_profile

RUNS = {
    "luna-sokoban-2026-12-12-final": ("native", [3, 7, 10]),
    "aim5-candidate-2026-12-13": ("direct", [13, 14, 15]),
    "aim5-rc2-2026-12-13": ("direct", [16, 17, 18]),
    "aim5-rc3-single-2026-12-13": ("direct", [19]),
}


def cli(root, script, *args, data=b"", codes=(0,)):
    """Run only this repository's trusted distribution, with no inherited query history."""
    argv = [sys.executable, "-B", "-S", str(PACKAGE / script), "--repo", str(root), *args]
    # The package intentionally imports helpers adjacent to each entry point.
    env = {key: os.environ[key] for key in ("PATH", "SystemRoot", "LANG") if key in os.environ}
    env.update(HOME=str(root), AIM_LEARNING_REGISTRY=str(root / "audit-only.sqlite3"))
    result = subprocess.run(argv, input=data, capture_output=True, timeout=30, cwd=PACKAGE, env=env)
    if result.returncode not in codes:
        raise RuntimeError(f"Unexpected {script} exit {result.returncode}")
    return json.loads(result.stdout)


def snapshot(root, dest, report):
    """Only copy profiles, relevant skill instructions and literal reference metadata."""
    for name in ("aim.profile.yaml", "aim.roles.yaml"):
        try:
            (dest / name).write_bytes(read_evidence(root, name))
        except FileNotFoundError:
            pass
    if (dest / "aim.roles.yaml").exists() and check_profiles(root, "roles")["valid"]:
        roles = read_roles_profile(root)[0]["aimProjectRoles"]["roles"]
        for role in roles.values():
            for skill in role.get("skills", []):
                if skill["source"] != "project" or skill["status"] not in ("available", "verified"):
                    continue
                target = dest / skill["path"]
                payload = read_evidence(root, skill["path"])
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    target.write_bytes(payload)
    paths = []
    for area in report["localities"]:
        for ref in area["references"]:
            if "kind" not in ref:
                continue
            target = dest / ref["path"]
            if ref["kind"] == "directory":
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
            if ref["field"] == "paths":
                paths.append(ref["path"])
    return paths


def projects(roots):
    counts = Counter()
    for root in sorted(set(p.resolve(strict=True) for p in roots)):
        if not (root / "aim.profile.yaml").is_file():
            raise ValueError("Each selected project needs a shared profile")
        report = check_localities(root)
        counts["projects"] += 1
        counts["profileValid"] += check_profiles(root, "repo")["valid"]
        counts["rolesPresent"] += (root / "aim.roles.yaml").is_file()
        counts["rolesValid"] += check_profiles(root, "roles")["valid"]
        counts["localitiesValid"] += report["valid"]
        counts["isolated"] += report["valid"] and not report["profileValid"]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp).resolve()
            paths = snapshot(root, dest, report)
            observed = set()
            features = set()
            for path in paths or ["no-declared-path"]:
                direct, native = [
                    cli(dest, "aim_route.py", "--file=" + path, *flags)
                    for flags in ([], ["--managed"])
                ]
                if (direct["route"], native["route"]) != ("direct", "native"):
                    raise ValueError("Unexpected route on an isolated fresh start")
                a, b = direct["advice"], native["advice"]
                if set(a["checks"]) != {"po", "tdo", "dev", "reviewer"} or set(b["checks"]) != {"po", "tdo"}:
                    raise ValueError("Missing or unexpected delivery checks")
                for key in ("localities", "tests", "risks", "rules", "projectSkills", "warnings"):
                    if a[key] != b[key]:
                        raise ValueError(f"Route mismatch for {key}")
                    if a[key]:
                        features.add(key)
                observed.update(a["localities"])
                counts["pairedStarts"] += 1
            counts["areasReturned"] += len(observed)
            counts["usableMaps"] += report["valid"] and bool(observed)
            counts["areasAvailable"] += len(report["localities"]) if report["valid"] else 0
            counts.update(features)
    return dict(counts)


def commands(command):
    """Recognize explicit Python entry points, excluding help, prose and heredoc data."""
    try:
        outer = shlex.split(command)
        if len(outer) == 3 and outer[1] in ("-c", "-lc") and Path(outer[0]).name in ("bash", "sh", "zsh"):
            command = outer[2]
        stop = None
        for line in command.splitlines():
            if stop:
                if line.strip() == stop:
                    stop = None
                continue
            marker = re.search(r"<<-?\s*['\"]?(\w+)", line)
            if marker:
                stop = marker.group(1)
            tokens = list(shlex.shlex(line, posix=True, punctuation_chars=";&|"))
            group = []
            for token in tokens + [";"]:
                if token not in (";", "&&", "||", "|", "&"):
                    group.append(token)
                    continue
                if len(group) >= 2 and Path(group[0]).name in ("python", "python3"):
                    argv = group[1:]
                    while argv and argv[0] in ("-B", "-S", "-u"):
                        argv.pop(0)
                    if argv and not set(argv).intersection({"-h", "--help"}):
                        yield Path(argv[0]).name, argv[1:]
                group = []
    except ValueError:
        return


def phase(path):
    hits = set()
    for line in path.read_bytes().splitlines():
        event = json.loads(line)
        item = event.get("item", {})
        if event["type"] != "item.completed" or item.get("type") != "command_execution":
            continue
        out = item.get("aggregated_output", "")
        for name, args in commands(item["command"]):
            if name == "aim_stories.py" and "continuation-context" in args and "Expecting value" in out:
                hits.add("contextInputError")
            if item.get("exit_code") != 0:
                continue
            if name == "aim_route.py" and re.search(r'"route"\s*:\s*"direct"', out):
                hits.add("route")
            if name == "aim_engineering.py":
                if "learning" in args and "recall" in args and '"lessons"' in out:
                    hits.add("recall")
                    if re.search(r'"lessons"\s*:\s*\[\s*\]', out):
                        hits.add("emptyRecall")
                if any(k in args for k in ("localities", "skills", "knowledge", "focus", "pitfalls")):
                    hits.add("otherLookups")
            if name == "aim_stories.py" and "dispatch-check" in args and re.search(r'"eligible"\s*:\s*true', out):
                hits.add("dispatch")
    ledger = path.parent / "source/.aim/product-backlog.json"
    if ledger.is_file():
        hits.add("ledger")
        for d in json.loads(ledger.read_bytes())["deliveries"]:
            hits.add("delivery")
            if d.get("coreReviews"):
                hits.add("coreReview")
    return hits


def archive(output):
    totals = {"native": Counter(), "direct": Counter()}
    for series, (route, runs) in RUNS.items():
        for number in runs:
            root = output / series / "runs" / f"run-{number:02d}"
            for step in ("phase1", "phase2"):
                totals[route]["phases"] += 1
                totals[route].update(phase(root / step / "events.jsonl"))
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", action="append", type=Path, default=[])
    parser.add_argument("--archive", type=Path)
    options = parser.parse_args()
    result = {"current": projects(options.project or [ROOT])}
    if options.archive:
        result["historical"] = archive(options.archive)
    print(json.dumps(result, indent=2, sort_keys=True))
