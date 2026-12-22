#!/usr/bin/env python3
"""Verify the published AIM package and its presentation on skills.sh."""
from __future__ import annotations

import argparse
import html
import json
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import urlopen

from validate_public_skill_cli import SKILL_NAME, _npx, _run, _validate_installed_package

SOURCE = "joneri/agile-iteration-method"
PACKAGE = Path(__file__).resolve().parents[1] / "skills" / SKILL_NAME
PAGE = f"https://www.skills.sh/{SOURCE}/{SKILL_NAME}"
DOWNLOAD = f"https://www.skills.sh/api/download/{SOURCE}/{SKILL_NAME}"
# The public installation uses the CLI version verified against the registry.
# Ordinary local readiness checks keep their own pinned, telemetry-free CLI.
CATALOG_CLI = "1.12.2"


def read_url(url: str) -> bytes:
    with urlopen(url, timeout=15) as response:
        return response.read(12 * 1024 * 1024)


def install_from_github() -> None:
    """Test one real installation from GitHub, with the CLI's normal reporting."""
    with tempfile.TemporaryDirectory(prefix="aim-catalog-") as name:
        root = Path(name)
        project = root / "project"
        project.mkdir()
        env = {key: os.environ[key] for key in (
            "PATH", "CI", "GITHUB_ACTIONS", "DO_NOT_TRACK", "DISABLE_TELEMETRY"
        ) if key in os.environ}
        env.update(HOME=str(root / "home"), TMPDIR=name, npm_config_cache=str(root / "npm-cache"))
        command = _npx(CATALOG_CLI) + [
            "add", SOURCE, "--skill", SKILL_NAME, "--agent", "codex", "--yes", "--copy",
        ]
        _run(command, cwd=project, env=env)
        _validate_installed_package(project / ".agents/skills" / SKILL_NAME, PACKAGE)


def snapshot_matches(data: bytes, expected: dict[str, str]) -> bool:
    # Compare in memory. Never follow catalog paths or execute downloaded code.
    files = json.loads(data)["files"]
    return len(files) == len(expected) and {f["path"]: f["contents"] for f in files} == expected


def _expanded_text(page: str) -> str:
    # skills.sh embeds the "Show more" HTML in streamed Next.js data. Read
    # only the referenced text, never execute scripts or count unrelated text.
    frames = re.findall(r'<script[^>]*>self\.__next_f\.push\((\[1,.*?\])\)</script>', page, re.S)
    stream = "".join(json.loads(frame)[1] for frame in frames)
    field = re.search(r'"restHtml":', stream)
    if not field:
        return ""
    value, _ = json.JSONDecoder().raw_decode(stream[field.end():])
    if not isinstance(value, str) or not value.startswith("$"):
        return value or ""
    # Larger strings use a record ID followed by a hexadecimal byte length.
    marker = re.search(r'(?:^|\n)' + re.escape(value[1:]) + r':T([0-9a-f]+),', stream)
    if not marker:
        return ""
    size = int(marker.group(1), 16)
    return stream[marker.end():].encode()[:size].decode()


def preview_matches(data: bytes, entry: str) -> bool:
    page = data.decode()
    visible = re.sub(r'<script\b.*?</script>', '', page, flags=re.S)
    preview = re.search(r'SKILL\.md</span>.*?(<h1\b.*?</h1>.*?)</div>', visible, re.S)
    if not preview:
        return False
    rendered = preview.group(1) + _expanded_text(page)
    text = html.unescape(re.sub(r'<[^>]*>', ' ', rendered))
    # Compare the complete wording, ignoring Markdown presentation syntax.
    # The downloadable files are additionally compared byte for byte.
    body = re.sub(r'\A---\n.*?\n---\n|<!--.*?-->', '', entry, flags=re.S)
    body = re.sub(r'^```\w*', '', body, flags=re.M)
    words = re.compile(r'(?:--)?[\w/]+(?:-[\w/]+)*')
    return words.findall(text) == words.findall(body)


def catalog_status(expected: dict[str, str]) -> tuple[bool, bool]:
    try:
        matches = snapshot_matches(read_url(DOWNLOAD), expected)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        matches = False
    try:
        visible = preview_matches(read_url(PAGE), expected["SKILL.md"])
    except HTTPError as exc:
        if exc.code != 404:
            raise
        visible = False
    return matches, visible


def synchronize(expected: dict[str, str], *, publish: bool, attempts: int = 13) -> bool:
    installed = False
    for attempt in range(attempts):
        if attempt:
            time.sleep(30)
        try:
            matches, visible = catalog_status(expected)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f"Catalog unavailable or unreadable ({type(exc).__name__})", flush=True)
            continue
        print(f"Check {attempt + 1}: package matches={matches}, preview matches={visible}", flush=True)
        if matches and visible:
            return True
        if publish and not matches and not installed:
            print("Verifying the public GitHub installation with the official skills CLI.", flush=True)
            install_from_github()
            installed = True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Allow one public install after a stable release.")
    args = parser.parse_args()
    manifest = json.loads((PACKAGE / "manifest.json").read_bytes())
    expected = {path: (PACKAGE / path).read_bytes().decode() for path in manifest["files"]}
    print(f"Checking AIM {manifest['productVersion']} ({len(expected)} files) at {PAGE}", flush=True)
    if synchronize(expected, publish=args.publish):
        return 0
    print(f"Could not confirm the current listing at {PAGE}. Check the catalog again in read-only mode.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
