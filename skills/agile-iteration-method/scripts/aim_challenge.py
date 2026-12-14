#!/usr/bin/env python3
# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_challenge.py
"""Compare one trusted, local test on clean and deliberately faulty copies.

Use a self-contained offline command after --, with paths relative to its copy.
The temporary directory isolates files, not execution. Only run trusted code.
A match reports an exit and failure text. Inspect the trace and cause separately.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import tempfile

from aim_quality.files import read_evidence


def prepare(args):
    """Snapshot explicit inputs once, before running either copy."""
    files = {}
    paths = [args.source, args.test, *args.include]
    if len(paths) > 64:
        raise ValueError("Use a focused test with at most 64 input files")
    remaining = 8_000_000
    for name in paths:
        path = Path(name)
        if path in files or path.anchor or ".." in path.parts or not path.parts:
            raise ValueError("Select distinct relative files inside the project")
        data = read_evidence(args.repo, name, maximum=remaining)
        remaining -= len(data)
        executable = os.name == "posix" and bool((args.repo / path).lstat().st_mode & stat.S_IXUSR)
        files[path] = data, executable
    source = Path(args.source)
    before, after = (s.encode() for s in args.replace)
    data, executable = files[source]
    if not before or before == after or data.find(before) < 0 or data.find(before) != data.rfind(before):
        raise ValueError("Choose one unique, nonempty source fragment and change it")
    return files, {**files, source: (data.replace(before, after, 1), executable)}


def run_copy(files, command, timeout):
    with tempfile.TemporaryDirectory(prefix="aim-check-") as directory, tempfile.TemporaryFile() as output:
        root = Path(directory)
        for path, (data, executable) in files.items():
            dest = root / path
            dest.parent.mkdir(exist_ok=True, parents=True)
            with dest.open("xb") as stream:
                stream.write(data)
            if executable:
                dest.chmod(0o700)
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "LANG", "LC_ALL") if k in os.environ}
        env.update(HOME=directory, USERPROFILE=directory, TMPDIR=directory, TMP=directory, TEMP=directory,
                   PWD=directory, NO_COLOR="1")
        with subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                              stdout=output, stderr=subprocess.STDOUT,
                              start_new_session=os.name == "posix") as process:
            try:
                code = process.wait(timeout=timeout)
            finally:
                if process.poll() is None:
                    if os.name == "posix":
                        os.killpg(process.pid, signal.SIGKILL)
                    else:
                        process.kill()
                    process.wait()
        output.seek(0)
        data = output.read(1_000_001)
        if len(data) > 1_000_000:
            raise ValueError("Output too large to compare. Run a narrower test")
        return code, data


def observe(args, report, stage, files):
    code, output = run_copy(files, args.command[1:], args.timeout)
    report[stage] = code
    if args.show_output:
        report[stage + "Tail"] = output[-4096:].decode("utf-8", errors="replace")
    return [line.strip() for line in output.splitlines() if line.strip()]


def matches_failure(lines, expected, assertion):
    """Match one failure at the end or immediately after a known test line."""
    if lines.count(expected) != 1:
        return False
    if assertion is None:
        return lines[-1] == expected
    index = lines.index(expected)
    return index > 0 and lines[index - 1] == assertion


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--source", required=True, help="Production file to edit in the second copy")
    parser.add_argument("--test", required=True, help="Unchanged project test file")
    parser.add_argument("--include", action="append", default=[], help="Another required file, repeatable")
    parser.add_argument("--replace", nargs=2, required=True, metavar=("BEFORE", "AFTER"))
    parser.add_argument("--expect", required=True, help="Exact failure line, last nonblank by default")
    parser.add_argument("--assertion", help="Exact test source line immediately preceding the failure in runner output")
    parser.add_argument("--show-output", action="store_true",
                        help="Include the last 4096 bytes of each run for local inspection. May contain sensitive data.")
    parser.add_argument("--timeout", type=int, default=30, help="Seconds per command, 1–300")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.command[:1] != ["--"] or len(args.command) < 2:
        parser.error("Supply the trusted test command after --")
    expected = args.expect.strip().encode()
    if not expected or len(expected.splitlines()) != 1 or not 1 <= args.timeout <= 300:
        parser.error("Supply one assertion line and a timeout of 1–300 seconds")

    report = dict(outcome="inconclusive", control=None, fault=None)
    try:
        clean, changed = prepare(args)
        assertion = None
        if args.assertion is not None:
            assertion = args.assertion.strip().encode()
            test, _ = clean[Path(args.test)]
            if not assertion or not any(line.strip() == assertion for line in test.splitlines()):
                raise ValueError("Select one assertion line in the unchanged test file")
        control = observe(args, report, "control", clean)
        if report["control"] != 0 or expected in control:
            report["reason"] = "The control must pass without the expected failure line"
        else:
            fault = observe(args, report, "fault", changed)
            if report["fault"] == 0:
                report["outcome"] = "survived"
            elif report["fault"] == 1 and matches_failure(fault, expected, assertion):
                report["outcome"] = "matched"
            else:
                report["reason"] = "Expected exit 1 with the unique failure line at the specified position"
    except subprocess.TimeoutExpired:
        report["reason"] = "Test command timed out"
    except (OSError, ValueError) as error:
        report["reason"] = str(error)
    print(json.dumps(report))
    return {"matched": 0, "survived": 1, "inconclusive": 2}[report["outcome"]]


if __name__ == "__main__":
    raise SystemExit(main())
