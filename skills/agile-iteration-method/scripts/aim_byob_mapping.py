# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_byob_mapping.py
"""Discover portable backlog fields in JSON samples without executing expressions."""
from __future__ import annotations

import re


_REQUIRED = ("uid", "title", "body", "revision", "state")
# Within one object, canonical names outrank equivalent aliases. Ties need
# an explicit choice. Never use row order or the values themselves to break ties.
_ALIASES = {
    "uid": {"id", "uuid", "objectid", "recordid", "itemid", "externalid"},
    "title": {"name", "summary", "subject", "headline"},
    "body": {"description", "desc", "details", "content", "text", "markdown"},
    "revision": {"version", "etag", "updated", "updatedat", "modified", "modifiedat",
                 "lastmodified", "lastmodifiedat", "lastactivityat", "datelastactivity"},
    "state": {"status", "stage", "phase", "column", "columnid", "listid", "closed", "done"},
    "key": {"number", "identifier", "issuenumber", "displayid", "shortid"},
    "url": {"weburl", "htmlurl", "shorturl", "permalink", "link"},
    "source": {"sourceid", "boardid", "projectid", "workspaceid", "collectionid"},
}
_SEGMENT = re.compile(r"(?!__)[\w-]+(?: [\w-]+)*")


def _simple(path):
    return (isinstance(path, str) and len(path) <= 512 and path.count(".") < 16
            and all(_SEGMENT.fullmatch(part) for part in path.split(".")))


def _paths(mapping):
    if not isinstance(mapping, dict) or mapping.keys() - _ALIASES.keys():
        raise ValueError("Choose known backlog fields for the mapping.")
    used = {}
    for field, path in mapping.items():
        if not _simple(path):
            raise ValueError(f"Expected a simple dotted field path for {field}.")
        if path in used and {field, used[path]} != {"uid", "key"}:
            raise ValueError(f"Conflicting paths for {field} and {used[path]}.")
        used[path] = field
    return mapping.copy()


def validate_mapping(mapping):
    """Check a complete declared mapping, including for an empty source."""
    result = _paths(mapping)
    missing = [field for field in _REQUIRED if field not in result]
    if missing:
        raise ValueError("Missing backlog mapping for " + ", ".join(missing) + ".")
    return result


def _read(row, field, path):
    value = row
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise ValueError(f"Missing field for {field} at {path}.")
        value = value[part]
    if field == "body" and value is None:
        return ""
    if field == "state" and isinstance(value, bool):
        return "true" if value else "false"
    if field in {"uid", "key", "state", "source", "revision"} and type(value) is int:
        return str(value)
    if not isinstance(value, str) or (field not in {"body", "url"} and not value.strip()):
        raise ValueError(f"Invalid value for {field} at {path}.")
    return value


def extract(row, mapping):
    """Return only the fields of the portable item, without provider metadata."""
    fields = validate_mapping(mapping)
    item = {field: _read(row, field, path) for field, path in fields.items()}
    item.setdefault("key", item["uid"])
    item.setdefault("url", "")
    return item


def _leaves(row, prefix=""):
    for name, value in row.items():
        if not isinstance(name, str) or not _SEGMENT.fullmatch(name):
            continue
        path = prefix + name
        if not _simple(path):
            continue
        if isinstance(value, dict):
            yield from _leaves(value, path + ".")
        else:
            yield path


def _candidate(path):
    parts = re.sub(r"[-_ ]", "", path.lower()).split(".")
    name = parts[-1]
    # Nested relationship fields describe a different entity. In particular
    # status.name cannot provide an item's title, and author.id is not its ID.
    if len(parts) > 1:
        parent = parts[-2]
        if parent in {"state", "status", "stage", "phase", "column", "list"}:
            return "state" if name in {"name", "label", "value", "id"} else None
        if parent in {"body", "content", "description"}:
            return "body" if name in {"markdown", "text", "value"} else None
        if any(p in {"author", "user", "assignee", "creator", "owner", "member", "parent",
                     "reporter", "project", "workspace", "board"} for p in parts[:-1]):
            return None
    return next((field for field, aliases in _ALIASES.items() if name == field or name in aliases), None)


def discover(samples, *, mapping=None):
    """Propose paths shared by every row. Report tied candidates separately."""
    if not isinstance(samples, (list, tuple)) or not samples or not all(isinstance(s, dict) for s in samples):
        raise ValueError("Supply at least one sample item as a JSON object in an array.")
    result = _paths({} if mapping is None else mapping)
    for field, path in result.items():
        for sample in samples:
            _read(sample, field, path)
    candidates = {}
    for path in _leaves(samples[0]):
        field = _candidate(path)
        if not field or field in result:
            continue
        if path in result.values() and not (field == "uid" and result.get("key") == path):
            continue
        try:
            for sample in samples:
                _read(sample, field, path)
        except ValueError:
            continue
        rank = (path.count("."), path.split(".")[-1].lower() != field)
        candidates.setdefault(field, {}).setdefault(rank, []).append(path)
    ambiguous = {}
    for field, by_rank in candidates.items():
        best = by_rank[min(by_rank)]
        if len(best) == 1:
            result[field] = best[0]
        else:
            ambiguous[field] = sorted(best)
    if "uid" in result and len({_read(row, "uid", result["uid"]) for row in samples}) != len(samples):
        raise ValueError("Choose a stable unique uid for each sample item.")
    missing = [field for field in _REQUIRED if field not in result and field not in ambiguous]
    return {"mapping": result, "missing": missing, "ambiguous": ambiguous}
