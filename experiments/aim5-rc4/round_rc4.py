"""One isolated AIM round with the frozen RC1 runner and just three new reviews."""
from __future__ import annotations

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
sys.dont_write_bytecode = True
sys.path.insert(0, str(RC1))
import campaign as runner
from campaign import pilot, require, read, sha, PILOT, ROOT, BUILDER, JUDGE, EFFORT

PREVIOUS = runner.OUT
OUT = ROOT / "output/aim5-rc4-2026-12-13"
runner.OUT = OUT
import reviews  # Bind only the new output before importing the RC1 review controller.

OLD_RESULTS = RC1 / "results-2026-12-13.json"
OLD_HASH = "5bd1368b712e89f6af4ca2d280018c93604e9059ba4039ae5ab1ec251d024bf3"
RULE = HERE / "protocol.json"


def baseline():
    require(sha(OLD_RESULTS) == OLD_HASH, "Historical scores changed")
    old = read(OLD_RESULTS)
    require((old["builder"], old["judge"], old["effort"]) == (BUILDER, JUDGE, EFFORT),
            "Wrong historical model or effort")
    require(old["manifest"] == sha(PREVIOUS / "manifest.json") and
            old["judgeRules"] == sha(PREVIOUS / "review-control/rules.json"), "RC1 provenance changed")
    m = read(PREVIOUS / "manifest.json")
    require(m["inputs"]["campaign.py"] == sha(RC1 / "campaign.py") and
            m["inputs"]["protocol.json"] == sha(RC1 / "protocol.json"), "RC1 control changed")
    policy = read(RULE)
    require(policy["study"] == OUT.name and policy["newBuilds"] == 3, "Wrong cohort")
    for cohort, expected in policy["otherResults"].items():
        path = HERE.parent / cohort / OLD_RESULTS.name
        require(sha(path) == expected, "Other historical results changed")
        historical = read(path)
        location = ROOT / "output" / read(path.parent / "protocol.json")["study"]
        require(historical["manifest"] == sha(location / "manifest.json") and
                historical["judgeRules"] == sha(location / "review-control/rules.json"), "History changed")
    return old, m


def setup():
    old, previous = baseline()
    pilot.verify(PILOT)
    source = runner.original()
    subprocess.run([sys.executable, ROOT / "scripts/build_public_skill.py", "--check"], cwd=ROOT, check=True)
    spec = read(RULE)
    require(spec["historicalResults"] == OLD_HASH and spec["newBuilds"] == 3, "Wrong allocation")
    rc1 = read(RC1 / "protocol.json")
    for key in ("historicalManifest", "builder", "judge", "effort", "entry", "build", "coverage"):
        require(spec[key] == rc1[key], "Build or coverage protocol drift")
    require(pilot.command(["docker", "image", "inspect", "--format", "{{.Id}}", source["imageId"]])
            == source["imageId"] and runner.AUTH.is_file(), "Local runtime unavailable")
    prior = ROOT / "output/aim5-rc2-2026-12-13" / "infrastructure" / BUILDER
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
    require(sha(package / "manifest.json") == spec["candidatePackage"] != old["candidatePackage"],
            "Unexpected candidate package")
    rng = random.Random(spec["seed"])
    ids = iter(rng.sample(range(1000, 10000), 9))
    trials = []
    for repeat in (1, 2, 3):
        trial = dict(id=f"run-{19+repeat}", method="rc4", repeat=repeat,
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
        require(all(t["initialCommit"] == trial["initialCommit"] for t in previous["trials"]), "Starter differs")
        trials.append(trial)
    order = [t["id"] for t in trials]
    rng.shuffle(order)
    review_map = {f"sample-{next(ids)}": ident for ident in order}
    for folder in ("aim5-candidate", "aim5-rc2", "aim5-rc3"):
        path = ROOT / "output" / read(HERE.parent / folder / "protocol.json")["study"]
        require(not set(review_map).intersection(read(path / "manifest.json")["reviews"]), "Anonymous ID reused")
    manifest = dict(study=runner.STUDY, image=source["imageId"], historical={}, trials=trials,
                    historicalResults=OLD_HASH, reviews=review_map,
                    inputs=pilot.inventory(control), package=pilot.inventory(package))
    pilot.save(OUT / "manifest.json", manifest)
    (OUT / "manifest.sha256").write_text(sha(OUT / "manifest.json") + "\n")
    reviews.freeze_rules()
    print("Frozen", sha(OUT / "manifest.json"), "RC4 package", sha(package / "manifest.json"), flush=True)


def check():
    baseline()
    m = runner.check()
    require(m["package"]["manifest.json"] == read(RULE)["candidatePackage"], "Candidate changed")
    require(m["historicalResults"] == OLD_HASH and m["inputs"][Path(__file__).name] == sha(Path(__file__))
            and m["inputs"]["protocol.json"] == sha(RULE), "Round changed")
    require([t["id"] for t in m["trials"]] == ["run-20", "run-21", "run-22"] and
            sorted(m["reviews"].values()) == ["run-20", "run-21", "run-22"], "Unexpected review scope")
    rules = reviews.rules()
    previous = read(PREVIOUS / "review-control/rules.json")
    for key in ("controller", "input", "seconds", "image", "model", "effort", "stage", "execution"):
        require(rules[key] == previous[key], f"Review conditions differ: {key}")
    return m


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("setup", "build", "check", "start", "lock"))
    parser.add_argument("sample", nargs="?")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    with (OUT / "build.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "setup":
            setup()
        m = check()
        if args.action == "build":
            for trial in m["trials"]:
                done = OUT / "runs" / trial["id"] / "result.json"
                if done.is_file():
                    require(read(done)["verified"], "Unverified prior trial")
                    continue
                runner.build(check(), trial)
        elif args.action in ("start", "lock"):
            require(args.sample in m["reviews"], "Only a new RC4 sample can be reviewed")
            if args.action == "start":
                reviews.start(args.sample, os.environ["CODEX_THREAD_ID"])
            else:
                reviews.lock(args.sample)
        else:
            print("Verified", len(m["trials"]), "new builds assigned", sorted(m["reviews"]))


if __name__ == "__main__":
    main()
