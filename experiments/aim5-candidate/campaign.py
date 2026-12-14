"""Fresh AIM builds and blind paired reviews. The original study stays read-only."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PILOT = ROOT / "output/luna-sokoban-2026-12-12-final"
OUT = ROOT / "output/aim5-candidate-2026-12-13"
AUTH = Path.home() / ".codex/auth.json"
STUDY = "76e59955e406589c94863621332f68ae4f33b83c463e3f56551f1a0dca9bd7b3"
JUDGE = "gpt-6.3-astra"
BUILDER = "gpt-6-luna"
EFFORT = "high"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def original():
    require(sha(PILOT / "manifest.json") == STUDY, "Original study changed")
    manifest = read(PILOT / "manifest.json")
    for name in ("run.py", "inputs.py"):
        require(sha(PILOT / "control" / name) == manifest["control"][name], "Pilot runner changed")
    return manifest


original()
sys.dont_write_bytecode = True
sys.path.insert(0, str(PILOT / "control"))
import run as pilot  # noqa: E402


@contextmanager
def session(base, model, image, protocol, mounts=(), *, method=None, skill=None):
    workspace, home, inputs = base / "workspace", base / "home", base / "input"
    (home / ".codex").mkdir(parents=True)
    (home / ".agents/skills").mkdir(parents=True, exist_ok=True)
    inputs.mkdir(exist_ok=True)
    if not workspace.exists():
        subprocess.run(["git", "init", "-q", "-b", "main", workspace], check=True)
    config = pilot.config(dict(protocol, model=model, reasoningEffort=EFFORT), judge=model == JUDGE)
    (home / ".codex/config.toml").write_text(config)
    if skill:
        pilot.copy_tree(skill, home / ".agents/skills" / skill.name, omit=())
    name = "aim5-study-" + uuid.uuid4().hex[:12]
    require(AUTH.is_file(), "Local Codex session required")
    try:
        pilot.docker_create(name, image, workspace, home, inputs, method, AUTH, protocol, extra=mounts)
        pilot.save(base / "input-mount.json", pilot.verify_input_mount(name, inputs))
        yield name, home
    finally:
        subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pilot.scrub_auth(home)


def verified(result, model):
    return (result["threadId"] and not result["modelAbort"] and result["modelRequested"] == model
            and result["reasoningRequested"] == EFFORT and result["audit"]["allAgentClientModelVerified"]
            and (result["exitCode"] == 0 or result["timedOut"]))


def smoke(model):
    m = original()
    pilot.verify(PILOT)
    base = OUT / "infrastructure" / model / uuid.uuid4().hex[:12]
    workspace = base / "workspace"
    with session(base, model, m["imageId"], m["protocol"]) as (name, home):
        isolation = json.loads(pilot.command(["docker", "exec", name, "python3", "-c",
            "import json,pathlib as p; print(json.dumps([p.Path('/runs').exists(),p.Path('/Users').exists(),"
            "any(p.Path('/root/.agents/skills').iterdir()),any(p.Path('/input').iterdir())]))"]))
        require(not any(isolation), "Isolation check failed")
        prompt = """Infrastructure check only. No product. Do not read credentials or change configuration.
Use real headless Chromium via require('/opt/browser/node_modules/playwright') to click a button that
increments a visible counter. Assert the displayed result is 1 and save /workspace/browser-proof.png.
Write /workspace/counter.txt containing just the observed value. Report briefly."""
        if model == BUILDER:
            prompt += """ Use only gpt-6-luna/high. Spawn exactly one fresh child with fork_turns none,
model gpt-6-luna and reasoning_effort high to write ONLY /workspace/child-proof.txt containing
CHILD-LUNA-PROBE. Wait for its completion."""
        result = pilot.phase(name, prompt, base / "execution", 300, model, EFFORT, home=home)
        require(verified(result, model) and not result["timedOut"], "Unverified model or incomplete smoke")
        require((workspace / "browser-proof.png").read_bytes().startswith(b"\x89PNG") and
                (workspace / "counter.txt").read_text().strip() == "1", "Missing browser proof")
        if model == BUILDER:
            require((workspace / "child-proof.txt").read_text().strip() == "CHILD-LUNA-PROBE"
                    and len(result["audit"]["sessions"]) == 2, "Missing Luna child")
            (base / "input/follow-up.md").write_text("RESUME-LUNA-PROBE")
            pilot.command(["docker", "start", name])
            pilot.verify_input_mount(name, base / "input")
            resumed = pilot.phase(name, "Read /input/follow-up.md and write its exact contents to "
                "/workspace/resumed-proof.txt. No new child. Finish.", base / "resumed", 90, model,
                EFFORT, resume=result["threadId"], home=home)
            require(verified(resumed, model) and not resumed["timedOut"] and
                    resumed["threadId"] == result["threadId"] and
                    (workspace / "resumed-proof.txt").read_text() == "RESUME-LUNA-PROBE", "Resume failed")
        else:
            require(len(result["audit"]["sessions"]) == 1, "Judge must work alone")
    receipt = dict(model=model, effort=EFFORT, image=m["imageId"], directory=base.name,
                   verified=True, execution=sha(base / "execution/execution.json"))
    pilot.save(base.parent / "ready.json", receipt)
    print(json.dumps(receipt), flush=True)


def setup():
    source = original()
    pilot.verify(PILOT)
    rule = read(HERE / "protocol.json")
    require((rule["historicalManifest"], rule["builder"], rule["judge"], rule["effort"], rule["newBuilds"])
            == (STUDY, BUILDER, JUDGE, EFFORT, 3), "Unexpected comparison protocol")
    subprocess.run([sys.executable, ROOT / "scripts/build_public_skill.py", "--check"], cwd=ROOT, check=True)
    old = read(PILOT / "assignments.json")
    anchors = {}
    for trial in old:
        for stage in ("phase1", "phase2"):
            pilot.anchored_source(PILOT, trial, stage)
            path = PILOT / "runs" / trial["id"] / stage
            require(verified(read(path / "execution.json"), BUILDER), "Historical model mismatch")
            for key in ("source-manifest.json", "execution.json"):
                anchors[str((path / key).relative_to(PILOT))] = sha(path / key)
    (OUT / "control").mkdir(parents=True)
    for name in ("protocol.json", "campaign.py"):
        shutil.copy2(HERE / name, OUT / "control" / name)
    package = OUT / "methods/aim/skills/agile-iteration-method"
    pilot.copy_tree(ROOT / "skills/agile-iteration-method", package, omit={"__pycache__", ".git"})
    trials = []
    rng = random.Random(rule["seed"])
    ids = iter(rng.sample(range(1000, 10000), 21))
    for repeat in range(1, 4):
        trial = dict(id=f"run-{repeat+12:02d}", method="candidate", repeat=repeat,
                     anonymous={s: "artifact-" + str(next(ids)) for s in ("phase1", "phase2")})
        base = OUT / "runs" / trial["id"]
        workspace = base / "workspace"
        pilot.copy_tree(PILOT / "control/starter", workspace)
        pilot.stage_inputs(PILOT / "control", base / "inputs-phase1", "phase1")
        subprocess.run(["git", "init", "-q", "-b", "main", workspace], check=True)
        subprocess.run(["git", "-C", workspace, "add", "."], check=True)
        env = dict(os.environ, GIT_AUTHOR_DATE="2026-12-12T00:00:00Z", GIT_COMMITTER_DATE="2026-12-12T00:00:00Z")
        subprocess.run(["git", "-C", workspace, "-c", "user.name=Benchmark starter", "-c",
                        "user.email=benchmark@localhost", "commit", "-qm", "Identical neutral starter"],
                       env=env, check=True)
        trial["initialCommit"] = pilot.command(["git", "-C", workspace, "rev-parse", "HEAD"])
        require(all(t["initialCommit"] == trial["initialCommit"] for t in old), "Starter differs")
        trials.append(trial)
    order = [t["id"] for t in old + trials]
    rng.shuffle(order)
    reviews = {f"sample-{next(ids)}": ident for ident in order}
    manifest = dict(study=STUDY, image=source["imageId"], historical=anchors, trials=trials,
                    reviews=reviews, inputs=pilot.inventory(OUT / "control"), package=pilot.inventory(package))
    pilot.save(OUT / "manifest.json", manifest)
    (OUT / "manifest.sha256").write_text(sha(OUT / "manifest.json") + "\n")
    print("Locked comparison", sha(OUT / "manifest.json"), "AIM package", sha(package / "manifest.json"), flush=True)


def check():
    source = original()
    pilot.verify(PILOT)
    require(sha(OUT / "manifest.json") == (OUT / "manifest.sha256").read_text().strip(), "Manifest changed")
    m = read(OUT / "manifest.json")
    require(m["study"] == STUDY and m["image"] == source["imageId"], "Baseline changed")
    require(m["inputs"] == pilot.inventory(OUT / "control"), "Study inputs changed")
    require(m["inputs"]["campaign.py"] == sha(Path(__file__)), "Build controller changed")
    require(m["package"] == pilot.inventory(OUT / "methods/aim/skills/agile-iteration-method"), "AIM changed")
    require(all(sha(PILOT / path) == digest for path, digest in m["historical"].items()), "Historical anchor changed")
    for trial in m["trials"]:
        base = OUT / "runs" / trial["id"]
        require(pilot.inventory(base / "inputs-phase1") == source["phase1Input"], "Phase one input changed")
        if not (base / "started.json").exists():
            require(pilot.inventory(base / "workspace", pilot.OMIT) == source["starter"], "Starter changed")
    return m


def freeze(base, trial, stage):
    snapshot = base / stage / "source"
    pilot.snapshot(base / "workspace", snapshot)
    target = OUT / "anonymous" / trial["anonymous"][stage]
    files = pilot.product_inventory(snapshot)
    for rel in files:
        dest = target / "source" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(snapshot / rel, dest)
    pilot.save(target / "manifest.json", dict(stage=stage, files=files))
    pilot.anchored_source(OUT, trial, stage)


def build(m, trial):
    base = OUT / "runs" / trial["id"]
    control = PILOT / "control"
    rule = read(OUT / "control/protocol.json")
    p = original()["protocol"]
    ready = read(OUT / "infrastructure" / BUILDER / "ready.json")
    require(ready["verified"] and ready["image"] == m["image"] and ready["model"] == BUILDER,
            "Missing Luna infrastructure proof")
    require(not (base / "started.json").exists(), "Already started. No replacement allowed")
    pilot.save(base / "started.json", dict(trial=trial["id"], manifest=sha(OUT / "manifest.json"),
               startedUtc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), readiness=ready))
    inputs = base / "input"
    pilot.copy_tree(base / "inputs-phase1", inputs, omit=())
    method = OUT / "methods/aim"
    print("Starting", trial["id"], "phase1", flush=True)
    with session(base, BUILDER, m["image"], p, method=method,
                 skill=method / "skills/agile-iteration-method") as (name, home):
        require(pilot.inventory(home / ".agents/skills/agile-iteration-method") == m["package"],
                "Installed skill differs from frozen package")
        prompt = ((inputs / "brief.md").read_text() + "\n\n" + rule["entry"] +
                  "\nAll child dispatches must explicitly select model gpt-6-luna and reasoning_effort high "
                  "with a fresh context. Read only the assigned skills and method source.\n")
        first = pilot.phase(name, prompt, base / "phase1", p["phaseSeconds"]["phase1"], BUILDER, EFFORT, home=home)
        freeze(base, trial, "phase1")
        require(verified(first, BUILDER), "Unverified builder or infrastructure error")
        print(trial["id"], "first version frozen", round(first["seconds"]), "seconds", flush=True)
        pilot.stage_inputs(control, base / "inputs-phase2", "phase2")
        pilot.copy_tree(base / "inputs-phase2", inputs, omit=())
        pilot.command(["docker", "start", name])
        pilot.save(base / "phase2-mount.json", pilot.verify_input_mount(name, base / "inputs-phase2"))
        prompt = ((inputs / "follow-up.md").read_text() +
                  "\nThe phase1 artifact is frozen; continue from your own current product and original requirements. "
                  "No external judge feedback is supplied. All model/authority limits still apply.\n")
        second = pilot.phase(name, prompt, base / "phase2", p["phaseSeconds"]["phase2"], BUILDER,
                             EFFORT, resume=first["threadId"], home=home)
        freeze(base, trial, "phase2")
        require(verified(second, BUILDER) and second["threadId"] == first["threadId"], "Invalid continuation")
        pilot.save(base / "result.json", dict(phase1=first, phase2=second, verified=True,
                   files={s: sha(base / s / "source-manifest.json") for s in ("phase1", "phase2")}))
        print(trial["id"], "second version frozen", round(second["seconds"]), "seconds", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("smoke-build", "smoke-judge", "setup", "build", "check"))
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "build.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action.startswith("smoke-"):
            smoke(BUILDER if args.action == "smoke-build" else JUDGE)
        elif args.action == "setup":
            setup()
            check()
        elif args.action == "check":
            print("Verified", len(check()["trials"]), "new trials")
        else:
            for trial in check()["trials"]:
                done = OUT / "runs" / trial["id"] / "result.json"
                if done.is_file():
                    require(read(done)["verified"], "Unverified prior trial")
                    continue
                build(check(), trial)


if __name__ == "__main__":
    main()
