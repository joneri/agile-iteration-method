"""Isolated source copies for tests that edit the repository under test."""
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LOCAL_DIRECTORIES = {
    ".git", ".aim", ".aim-local", ".venv", ".playwright-cli",
    "output", "site", "release-assets",
}
_ignore_cache = shutil.ignore_patterns("__pycache__", "*.py[co]", ".DS_Store")


def _ignore(directory, names):
    ignored = _ignore_cache(directory, names)
    if Path(directory) == ROOT:
        # A nested .aim or output directory may be part of a real fixture.
        ignored.update(LOCAL_DIRECTORIES.intersection(names))
    return ignored


def copy_source_tree(destination: Path) -> Path:
    return Path(shutil.copytree(ROOT, destination, ignore=_ignore))
