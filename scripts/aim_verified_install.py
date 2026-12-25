"""Verify a portable AIM skill against a separately trusted tree digest."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile


def inventory(root: Path, version: str | None = None) -> str:
    hashes = {}
    if root.is_symlink() or getattr(root, "is_junction", lambda: False)() or not root.is_dir():
        raise ValueError("Expected a real package directory.")
    pending = [root]
    while pending:
        for entry in pending.pop().iterdir():
            if entry.is_symlink() or getattr(entry, "is_junction", lambda: False)():
                raise ValueError("Links are not supported.")
            if entry.is_dir():
                pending.append(entry)
            elif entry.is_file():
                hashes[entry.relative_to(root).as_posix()] = hashlib.sha256(entry.read_bytes()).hexdigest()
            else:
                raise ValueError("Unexpected package entry.")
    if not {"manifest.json", "SKILL.md"} <= hashes.keys():
        raise ValueError("Missing skill or manifest.")
    manifest = json.loads((root / "manifest.json").read_bytes())
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise ValueError("Invalid manifest.")
    names = manifest["files"]
    if not all(isinstance(name, str) for name in names) or sorted(names) != sorted(hashes):
        raise ValueError("Package inventory differs from the manifest.")
    if version is not None and (not version.strip() or manifest.get("productVersion") != version):
        raise ValueError("Unexpected product version.")
    raw = json.dumps(hashes, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def verify(root, version, expected):
    if inventory(root, version) != expected:
        raise ValueError("Package digest differs from the trusted digest.")


def install(source, target, version, expected, previous):
    verify(source, version, expected)
    if target.name != "agile-iteration-method" or target.is_symlink():
        raise ValueError("Choose a dedicated agile-iteration-method directory.")
    if source.resolve().is_relative_to(target.resolve()) or target.resolve().is_relative_to(source.resolve()):
        raise ValueError("Source and target must be separate.")
    if target.exists() != (previous is not None):
        raise ValueError("Supply --replace-sha256 only for an existing installation.")
    if previous is not None:
        verify(target, None, previous)

    # Keep recovery material on the same volume. Never automatically discard
    # the original installation when a rename or rollback fails.
    work = Path(tempfile.mkdtemp(dir=target.parent, prefix=".aim-install-"))
    staged, old = work / "new", work / "old"
    try:
        shutil.copytree(source, staged, symlinks=True, copy_function=shutil.copyfile)
        verify(staged, version, expected)
        if previous is not None:
            target.rename(old)
        try:
            if previous is not None:
                verify(old, None, previous)
            if target.is_symlink() or target.exists():
                raise ValueError("Destination appeared during installation.")
            staged.rename(target)
            try:
                verify(target, version, expected)
            except BaseException:
                target.rename(staged)
                raise
        except BaseException:
            if old.exists() and not (target.exists() or target.is_symlink()):
                old.rename(target)
            raise
        if previous is not None:
            shutil.rmtree(old)
    finally:
        if old.exists() or old.is_symlink():
            print(f"Review retained backup at {old}", file=sys.stderr)
        else:
            shutil.rmtree(work)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("digest", "verify", "install"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--version", required=True)
        if name == "install":
            cmd.add_argument("--source", required=True, type=Path)
            cmd.add_argument("--target", required=True, type=Path)
            cmd.add_argument("--replace-sha256")
        else:
            cmd.add_argument("--package", required=True, type=Path)
        if name != "digest":
            cmd.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        if args.command == "install":
            install(args.source, args.target, args.version, args.sha256, args.replace_sha256)
        elif args.command == "verify":
            verify(args.package, args.version, args.sha256)
        else:
            print(inventory(args.package, args.version))
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"AIM package check failed: {exc}")


if __name__ == "__main__":
    main()
