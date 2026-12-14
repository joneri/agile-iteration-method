"""One disposable, offline storage fault per RC2 product. No model or grading calls."""
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "output/aim5-rc2-2026-12-13"


def run():
    manifest = (OUT / "manifest.json").read_bytes()
    record = json.loads((HERE.parent / "results-2026-12-13.json").read_bytes())
    if hashlib.sha256(manifest).hexdigest() != record["manifest"]:
        raise ValueError("Wrong round")
    image = json.loads(manifest)["image"]
    for number in ("16", "17", "18"):
        phase = OUT / "runs" / ("run-" + number) / "phase2"
        source = phase / "source"
        source_manifest = (phase / "source-manifest.json").read_bytes()
        tracked = json.loads((phase.parent / "result.json").read_bytes())
        if hashlib.sha256(source_manifest).hexdigest() != tracked["files"]["phase2"]:
            raise ValueError("Wrong source manifest")
        expected = json.loads(source_manifest)
        actual = {f.relative_to(source).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
                  for f in source.rglob("*") if f.is_file() and not f.is_symlink()}
        if actual != expected or any(f.is_symlink() for f in source.rglob("*")):
            raise ValueError("Changed source or symlink in " + str(source))
        subprocess.run(["docker", "run", "--rm", "--pull=never", "--network=none",
                        "--cap-drop=ALL", "--security-opt=no-new-privileges",
                        "--memory=2g", "--cpus=2", "--pids-limit=512", "--workdir=/tmp",
                        "--mount", f"type=bind,src={source},dst=/source,readonly",
                        "--mount", f"type=bind,src={HERE / 'check_persistence.cjs'},dst=/probe.cjs,readonly",
                        image, "node", "/probe.cjs", number], check=True, timeout=60)


if __name__ == "__main__":
    run()
