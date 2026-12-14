"""Descriptive builder evidence from the frozen RC4 archive, independent of scoring."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "output" / json.loads((HERE / "protocol.json").read_bytes())["study"]


def inspect_phase(phase):
    raw = (phase / "events.jsonl").read_bytes()
    changes, starts, tests, lookups, browsers, temporary = [], [], [], [], [], []
    for line, event in enumerate(map(json.loads, raw.splitlines()), 1):
        if event.get("type") != "item.completed":
            continue
        item = event.get("item", {})
        if item.get("type") == "file_change" and item.get("changes"):
            changes.append(dict(line=line, paths=[c["path"].removeprefix("/workspace/") for c in item["changes"]]))
        if item.get("type") != "command_execution":
            continue
        cmd, code = item.get("command", ""), item.get("exit_code")
        if "aim_route.py" in cmd and code == 0:
            for output in item.get("aggregated_output", "").splitlines():
                if output.startswith('{"route"'):
                    route = json.loads(output)
                    hints = route.get("advice", {})
                    starts.append(dict(line=line, route=route["route"], checks=list(hints.get("checks", {})),
                                       testHints=hints.get("testHints", []), lessons=len(hints.get("lessons", []))))
        if code == 0 and "aim_engineering.py" in cmd and " focus " in cmd:
            lookups.append(line)
        if re.search(r"\b(?:npm test|node --test)\b", cmd):
            tests.append(dict(line=line, shellExit=code))
        if code == 0 and re.search(r"""require\(['"]playwright['"]\)""", cmd):
            browsers.append(line)
        if code == 0 and re.search(r"node /tmp/sokoban-(browser|replay)-check\.cjs", cmd):
            temporary.append(line)
    files = sorted((phase / "source").rglob("*.test.*"))
    return dict(logSha256=hashlib.sha256(raw).hexdigest(), starts=starts,
                firstRecordedChange=changes[0] if changes else None, focusCommandLines=lookups,
                testCommandGroups=tests, playwrightCommandLines=browsers,
                temporaryBrowserScriptLines=temporary,
                savedTests=[dict(path=str(path.relative_to(phase / "source")),
                                 declarations=len(re.findall(r"^test\(", path.read_text(), re.M)),
                                 mentionsPlaywright="playwright" in path.read_text().lower())
                            for path in files])


if __name__ == "__main__":
    report = {name: {stage: inspect_phase(OUT / "runs" / name / stage) for stage in ("phase1", "phase2")}
              for name in ("run-20", "run-21", "run-22")}
    print(json.dumps(report, indent=2))
