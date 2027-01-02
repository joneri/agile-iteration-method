"""Exercise the packaged AIM scope command in a disposable, non-Git project."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

CLI = Path(__file__).resolve().parents[2] / "skills/agile-iteration-method/scripts/aim_orchestrate.py"


def scope(root, **extra):
    request = dict(paths=["Assets/Balance.json"], **extra)
    run = subprocess.run(
        [sys.executable, "-B", str(CLI), "scope", "--repo", str(root)],
        input=json.dumps(request), text=True, capture_output=True, cwd=root,
        env={**os.environ, "PATH": str(root / "empty-bin")}, timeout=20,
    )
    if run.returncode:
        raise RuntimeError(run.stderr)
    return json.loads(run.stdout)


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        (root / "Assets").mkdir()
        (root / "Library").mkdir()
        (root / ".gitignore").write_text("Library/\n")
        balance = root / "Assets/Balance.json"
        audio = root / "Assets/Audio.json"
        balance.write_text('{"price":10}')
        audio.write_text('{"volume":3}')
        baseline = scope(root)["baseline"]
        snapshot = json.loads((root / baseline["path"]).read_bytes())
        if snapshot["kind"] != "files":
            raise RuntimeError("Expected ordinary file comparison.")

        def check(label, outside):
            report = scope(root, baseline=baseline)
            if report.get("checked") is not True or report["outside"] != outside:
                raise RuntimeError(report)
            print(label, json.dumps(report["outside"]))

        balance.write_text('{"price":12}')
        check("Only the intended edit", [])
        audio.write_text('{"volume":4}')
        check("Another file changed", ["Assets/Audio.json"])
        (root / "Library/cache.bin").write_bytes(b"new")
        check("Generated file added", ["Assets/Audio.json", "Library/cache.bin"])
        if audio.read_text() != '{"volume":4}' or (root / ".git").exists():
            raise RuntimeError("Unexpected workspace mutation.")


if __name__ == "__main__":
    main()
