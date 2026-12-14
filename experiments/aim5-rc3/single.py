"""Run one RC3 product and one anonymous review using the frozen original controllers."""
import argparse
import fcntl
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
RC1 = HERE.parent / "aim5-candidate"
RC2 = HERE.parent / "aim5-rc2"
sys.dont_write_bytecode = True
sys.path.insert(0, str(RC1))
import campaign as runner
from campaign import BUILDER, JUDGE, EFFORT, PILOT, ROOT, pilot, read, require, sha

OUT = ROOT / "output/aim5-rc3-single-2026-12-13"
OLD = ROOT / "output/aim5-rc2-2026-12-13"
RULE = HERE / "protocol.json"
PREVIOUS = RC2 / "results-2026-12-13.json"
IDENT = "run-19"
runner.OUT = OUT
import reviews  # Read and write only the new assessment.


def controls():
    spec = read(RULE)
    old = read(PREVIOUS)
    require(spec["historicalResults"] == sha(PREVIOUS), "Historical summary changed")
    require(old["manifest"] == sha(OLD / "manifest.json") and
            old["judgeRules"] == sha(OLD / "review-control/rules.json"), "RC2 provenance changed")
    require(spec["newBuilds"] == 1 and OUT.name == spec["study"], "Expected one new product")
    previous = read(OLD / "control/protocol.json")
    for key in ("historicalManifest", "builder", "judge", "effort", "entry", "build"):
        require(spec[key] == previous[key], f"Build conditions changed: {key}")
    require((spec["builder"], spec["judge"], spec["effort"]) == (BUILDER, JUDGE, EFFORT),
            "Wrong models or effort")
    require(read(OLD / "manifest.json")["inputs"]["campaign.py"] == sha(RC1 / "campaign.py"),
            "Build controller changed")
    return spec


def setup():
    spec = controls()
    pilot.verify(PILOT)
    source = runner.original()
    subprocess.run([sys.executable, ROOT / "scripts/build_public_skill.py", "--check"], cwd=ROOT, check=True)
    require(pilot.command(["docker", "image", "inspect", "--format", "{{.Id}}", source["imageId"]])
            == source["imageId"] and runner.AUTH.is_file(), "Local runtime unavailable")
    prior = OLD / "infrastructure" / BUILDER
    ready = read(prior / "ready.json")
    proof = prior / ready["directory"]
    first = read(proof / "execution/execution.json")
    resumed = read(proof / "resumed/execution.json")
    require(ready["verified"] and ready["execution"] == sha(proof / "execution/execution.json") and
            ready["image"] == source["imageId"] and ready["effort"] == EFFORT and
            runner.verified(first, BUILDER) and runner.verified(resumed, BUILDER) and
            first["threadId"] == resumed["threadId"], "Prior readiness unverified")
    control = OUT / "control"
    control.mkdir(parents=True)
    for path in (RULE, Path(__file__), RC1 / "campaign.py"):
        shutil.copy2(path, control / path.name)
    pilot.save(OUT / "infrastructure" / BUILDER / "ready.json", ready)
    package = OUT / "methods/aim/skills/agile-iteration-method"
    pilot.copy_tree(ROOT / "skills/agile-iteration-method", package, omit={"__pycache__", ".git"})
    require(sha(package / "manifest.json") == spec["candidatePackage"] != read(PREVIOUS)["candidatePackage"],
            "Unexpected AIM package")
    ids = iter(random.Random(spec["seed"]).sample(range(1000, 10000), 3))
    trial = dict(id=IDENT, method="rc3", repeat=1,
                 anonymous={s: "artifact-" + str(next(ids)) for s in ("phase1", "phase2")})
    sample = "sample-" + str(next(ids))
    require(all(sample not in read(path / "manifest.json")["reviews"] for path in
                (OLD, ROOT / "output/aim5-candidate-2026-12-13")), "Review identity reused")
    base = OUT / "runs" / IDENT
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
    require(all(t["initialCommit"] == trial["initialCommit"] for t in read(OLD / "manifest.json")["trials"]),
            "Starter differs")
    manifest = dict(study=runner.STUDY, image=source["imageId"], historical={}, trials=[trial],
                    historicalResults=sha(PREVIOUS), reviews={sample: IDENT},
                    inputs=pilot.inventory(control), package=pilot.inventory(package))
    pilot.save(OUT / "manifest.json", manifest)
    (OUT / "manifest.sha256").write_text(sha(OUT / "manifest.json") + "\n")
    reviews.freeze_rules()
    print("Frozen", sha(OUT / "manifest.json"), "RC3 package", sha(package / "manifest.json"), flush=True)


def check():
    spec = controls()
    m = runner.check()
    require(m["historicalResults"] == sha(PREVIOUS) and m["inputs"][Path(__file__).name] == sha(Path(__file__))
            and m["inputs"]["protocol.json"] == sha(RULE) and
            m["package"]["manifest.json"] == spec["candidatePackage"], "Study changed")
    require([t["id"] for t in m["trials"]] == [IDENT] and list(m["reviews"].values()) == [IDENT],
            "Unexpected build or review")
    rules = reviews.rules()
    previous = read(OLD / "review-control/rules.json")
    for key in ("controller", "input", "seconds", "image", "model", "effort", "stage", "execution"):
        require(rules[key] == previous[key], f"Review conditions differ: {key}")
    return m


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("setup", "build", "check", "start", "lock"))
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "build.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "setup":
            setup()
        m = check()
        sample = next(iter(m["reviews"]))
        if args.action == "build":
            runner.build(m, m["trials"][0])
        elif args.action == "start":
            reviews.start(sample, os.environ["CODEX_THREAD_ID"])
        elif args.action == "lock":
            reviews.lock(sample)
        else:
            print("Verified one assignment", IDENT, sample)
