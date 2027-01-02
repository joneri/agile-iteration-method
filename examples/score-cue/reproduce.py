"""Reproduce the role files and replay two Story decisions in disposable storage."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCRIPTS = ROOT / "skills/agile-iteration-method/scripts"
PAGES = ROOT / "github-pages/assets/score-cue"


def run(script, *args, data=None):
    return subprocess.run(
        [sys.executable, "-B", script, *args], cwd=ROOT, check=True, timeout=60,
        input=json.dumps(data or {}), text=True, stdout=subprocess.PIPE,
    ).stdout


def check(actual, expected):
    if actual != expected:
        raise ValueError(f"Expected {expected!r}, got {actual!r}")


def configure(folder):
    target, home = folder / "score-cue", folder / "home"
    target.mkdir()
    home.mkdir()
    shutil.copytree(HERE / "skills", target / "skills")
    shutil.copyfile(HERE / "requirements.md", target / "requirements.md")
    for action in ("--dry-run", "--apply"):
        run(ROOT / "scripts/aim_install.py", "--non-interactive", "--target", target,
            "--home", home, "--adapter", "codex", action)

    def engineering(*args):
        return json.loads(run(SCRIPTS / "aim_engineering.py", "--repo", target, *args))

    profile = target / "aim.roles.yaml"
    check(profile.read_bytes(), (HERE / "before.yaml").read_bytes())
    help_text = run(SCRIPTS / "aim_engineering.py", "--repo", target, "profiles", "--help")
    if "--preview-binding" in help_text:
        result = engineering("profiles", "--only", "roles",
                             "--preview-binding", "dev", "score-layout", "skills/score-layout.md",
                             "--preview-binding", "reviewer", "score-review", "skills/score-review.md")
        check(result["valid"], True)
        proposed = result["preview"].encode("utf-8")
        check(proposed, (HERE / "after.yaml").read_bytes())
        check(sha256(profile.read_bytes()).hexdigest(), result["originalSha256"])
        print("Installer and preview match before.yaml and after.yaml byte for byte.")
    else:
        print("No binding preview. Checking the supplied after.yaml with the installed skill.")
        proposed = (HERE / "after.yaml").read_bytes()
    profile.write_bytes(proposed)
    check(engineering("profiles", "--only", "roles")["valid"], True)
    for phase, skill in (("implementation", "score-layout"), ("review", "score-review")):
        for page in ("index.html", "pace.html"):
            focus = engineering("focus", "--phase", phase, "--file", page)
            check(focus["projectSkills"], [dict(id=skill, path=f"skills/{skill}.md")])
        print(phase, skill)
    return target


def replay(target):
    token = None

    def stories(command, **body):
        nonlocal token
        args = ["--repo", target, command]
        if body:
            args.append("--receipt")
            if token:
                args.extend(["--expected-sha256", token])
        response = json.loads(run(SCRIPTS / "aim_stories.py", *args, data=body))
        token = response.get("storeSha256", token)
        return response

    print("Disposable simulation. No new agents, playtests or human decisions.")
    stories("import", **json.loads((HERE / "stories.json").read_text()))
    stories("move", column="in_progress", storyIds=["US-CUE", "US-PACE"])
    for story, page, digest, finding in [
        ("US-CUE", "index.html", "90fd4fab74ad7085e2927c5b571b83f30d49d22cf52ae3f99879354cea30577f",
         "At 320px the gain stayed visible after one action and cleared on reset after 30."),
        ("US-PACE", "pace.html", "010e623c753921bbd5128af3195116525a1ac91afb8109c7a95ed8e2cbc57a26",
         "Six and three actions reached the same goal. Resetting one left the other intact."),
    ]:
        data = (PAGES / page).read_bytes()
        check(sha256(data).hexdigest(), digest)
        (target / page).write_bytes(data)
        stories("move", column="review", storyIds=[story], proof=dict(
            author="example-builder-" + story, reviewer="example-reviewer",
            sourcePaths=[page], summary="Replay of the recorded observation for " + page,
            criteria={story + "/AC-PLAY": finding}))
    check(sorted(d["deliveryId"] for d in stories("approvals")["deliveries"]), ["US-CUE", "US-PACE"])
    stories("finish", storyIds=["US-CUE"], decision="Simulated owner accepts the cue in this test only.")
    # Every read starts a new process. Supply no previous state to the reader.
    board = stories("board")
    check(board["issues"], [])
    columns = {s["id"]: s["column"] for s in board["stories"]}
    check(columns, {"US-CUE": "done", "US-PACE": "review"})
    pending = [d["deliveryId"] for d in stories("approvals")["deliveries"]]
    check(pending, ["US-PACE"])
    print("Reopened board", columns)
    print("Awaiting a decision", pending)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temporary:
        replay(configure(Path(temporary)))
