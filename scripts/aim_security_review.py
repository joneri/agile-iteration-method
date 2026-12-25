"""Bind a release security review to the candidate and finding inventory."""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import sys

REVIEW = Path("docs/security/release-review.json")
FINDINGS = REVIEW.with_name("findings.json")
INPUTS = (
    "VERSION", "install.sh", "install", "scripts", "skills/agile-iteration-method",
    ".github/workflows", "aim-ui", "adapters", "schemas", "docs/workflow",
    "github-pages/assets", "tests", "docs/security", "CHANGELOG.md", "index.html", "school.html",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def reviewed_files(repo: Path) -> dict[str, str]:
    files = {}
    for name in INPUTS:
        root = repo / name
        if root.is_symlink():
            raise ValueError(f"Linked release input: {name}")
        for path in (root.rglob("*") if root.is_dir() else [root]):
            rel = path.relative_to(repo)
            if rel == REVIEW or "__pycache__" in rel.parts or path.name == ".DS_Store":
                continue
            require(not path.is_symlink(), f"Linked release input: {rel}")
            if path.is_file():
                files[rel.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def fingerprint(files: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate security review key: {key}")
        result[key] = value
    return result


def load(path):
    require(path.is_file() and not path.is_symlink(), f"Missing security input: {path.name}")
    obj = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(isinstance(obj, dict), f"Expected an object in {path.name}")
    return obj


def field(item, name):
    value = item.get(name)
    require(isinstance(value, str) and value.strip(), f"Missing security review field: {name}")
    return value


def check(repo: Path):
    review, inventory = load(repo / REVIEW), load(repo / FINDINGS)
    require(field(review, "version") == (repo / "VERSION").read_text().strip(), "Wrong reviewed version")
    field(review, "reviewer")
    today = date.today()
    require(date.fromisoformat(field(review, "reviewedOn")) <= today, "Future security review")
    files = reviewed_files(repo)
    require(field(review, "sourceSha256") == fingerprint(files), "Stale security review")
    require({"Socket", "Snyk"} <= inventory.keys(), "Missing provider inventory")
    ids = set()
    for provider, entries in inventory.items():
        require(provider.strip() and "/" not in provider and isinstance(entries, list), "Invalid provider")
        for identifier in entries:
            require(isinstance(identifier, str) and identifier.strip(), "Invalid finding ID")
            key = f"{provider}/{identifier}"
            require(key not in ids, f"Repeated finding: {key}")
            ids.add(key)
    decisions = review.get("decisions")
    require(isinstance(decisions, dict) and ids == decisions.keys(), "Unreviewed or stale finding IDs")
    for key, item in decisions.items():
        require(isinstance(item, dict), f"Invalid decision for {key}")
        status = field(item, "status")
        require(status in ("mitigated", "false-positive", "exception"), f"Unresolved finding: {key}")
        field(item, "rationale")
        field(item, "residualRisk")
        proof = Path(field(item, "evidence"))
        require(proof.as_posix() in files, f"Missing or unbound evidence: {key}")
        if status == "exception":
            field(item, "owner")
            require(date.fromisoformat(field(item, "expiresOn")) > today, f"Expired exception: {key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "fingerprint"))
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        if args.action == "check":
            check(args.repo)
            print("Release security review passed.")
        else:
            print(fingerprint(reviewed_files(args.repo)))
    except (OSError, ValueError) as exc:
        sys.exit(f"Release security review failed: {exc}")
