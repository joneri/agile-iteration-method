# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/reflection.py
"""Bounded project history. Review text is local, untrusted, historical evidence."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .files import read_evidence

MAX_REPORTS = 12
MAX_DELIVERIES = 8
MAX_FINDINGS = 3


def _tokens(text):
    return set(re.findall(r"[^\W_]{2,}", text.casefold())) - {
        "the", "and", "with", "was", "for", "och", "med", "det", "att", "som", "för"}


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate fields in review history")
    return result


def _list(record, key):
    items = record.get(key, [])
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("Invalid history entries")
    return items


def _label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[\w.-]{1,100}", value):
        raise ValueError("Invalid history identifier")
    return value


def _read_review(root, ref, paths):
    if not isinstance(ref, dict):
        raise ValueError("Invalid receipt")
    digest = ref.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid review digest")
    path = f".aim/review-{digest}.json"
    if ref.get("path") != path:
        raise ValueError("Expected a project review receipt")
    raw = read_evidence(root, path)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Changed review")
    review = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(review, dict) or review.get("reviewMode") not in ("independent", "self", "unavailable"):
        raise ValueError("Invalid review")
    items = []
    for finding in _list(review, "findings"):
        if finding.get("severity") != "material":
            continue
        description = finding.get("description")
        if (finding.get("status") not in ("open", "resolved")
                or not isinstance(description, str) or not description.strip()):
            raise ValueError("Invalid finding")
        identifier = finding.get("id")
        if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 256:
            raise ValueError("Invalid finding id")
        items.append(dict(id=identifier, status=finding["status"],
                          description=" ".join(description.split())[:800],
                          reviewMode=review["reviewMode"], source=dict(path=path, sha256=digest)))
    overlap = any(isinstance(source.get("path"), str) and source["path"] in paths
                  for source in _list(review, "sources")) if paths else False
    return items, overlap


def _history_sources(deliveries, result):
    for delivery in reversed(deliveries[-MAX_DELIVERIES:]):
        ident = _label(delivery.get("id"))
        history = _list(delivery, "reworkHistory")
        result["truncated"] |= len(history) > MAX_REPORTS
        for index in reversed(range(max(0, len(history) - MAX_REPORTS), len(history))):
            row = history[index]
            reason = row.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError("Invalid rework reason")
            entry = dict(delivery=ident, reworkIndex=index, reason=" ".join(reason.split())[:800])
            entry["from"] = _label(row.get("from"))
            refs = _list(row, "reviewEvidence")
            yield ident, refs[0] if refs else None, entry
        for ref in reversed(_list(delivery, "reviewEvidence")):
            yield ident, ref, None
        for core in reversed(_list(delivery, "coreReviews")):
            yield ident, core.get("report"), None


def _collect(root, deliveries, result, terms, paths, matches):
    entries = {}
    rework = []
    for index, (delivery, ref, event) in enumerate(_history_sources(deliveries, result)):
        if index >= MAX_REPORTS:
            result["truncated"] = True
            break
        if event:
            rework.append(event)
            if ref is None:
                continue
        try:
            items, overlap = _read_review(root, ref, paths)
        except (ValueError, OSError, RecursionError):
            if not result["warnings"]:
                result["warnings"].append("Some project reviews could not be verified. History is incomplete.")
            continue
        result["reviewsRead"] += 1
        if paths and overlap:
            matches.add(ref["sha256"])
        if event:
            event["priorReview"] = dict(path=ref["path"], sha256=ref["sha256"])
            continue
        for item in items:
            key = (delivery, item["id"])
            if key not in entries:
                entries[key] = dict(delivery=delivery, **item)
            elif item["status"] == "open" and entries[key]["status"] == "resolved":
                latest = entries[key]
                previous = latest.get("previousDescription", "")
                if not previous or len(terms & _tokens(item["description"])) > len(terms & _tokens(previous)):
                    latest.update(previousOpen=item["source"], previousDescription=item["description"])
    return list(entries.values()), rework


def _rank(items, terms, filtered, automatic):
    ranked = []
    for item in items:
        labels = item["delivery"] + " " + item.get("id", "")
        # A reused identifier cannot combine weak matches from unrelated reviews.
        hits = max(len(terms & _tokens(labels + " " + item.get(key, "")))
                   for key in ("description", "previousDescription", "reason"))
        if automatic and (hits < 2 or hits * 2 < len(terms)):
            continue
        if filtered and not hits:
            continue
        priority = (hits, item.get("from") == "acceptance", item.get("status") == "open",
                    "previousOpen" in item)
        ranked.append((priority, item))
    return sorted(ranked, key=lambda pair: pair[0], reverse=True)


def _pointer(item):
    # Only structured locators go into ordinary delivery and handoff payloads.
    keys = ("delivery", "reviewMode", "status", "source", "previousOpen",
            "reworkIndex", "from", "priorReview")
    pointer = {key: item[key] for key in keys if key in item}
    if re.fullmatch(r"[A-Za-z0-9._-]{1,100}", item.get("id", "")):
        pointer["id"] = item["id"]
    return pointer


def project_history(root, text="", *, automatic=False, paths=()):
    """Prefer the final review, then newest core review for each delivery/finding."""
    result = dict(findings=[], rework=[], warnings=[], truncated=False, reviewsRead=0)
    matches = set()
    terms = _tokens(text)
    files = {path.as_posix() for path in paths} if automatic and not text.strip() else set()
    if automatic:
        terms = {word for word in terms if len(word) >= 3}
    if automatic and not files and len(terms) < 2:
        return result
    try:
        try:
            raw = read_evidence(root, ".aim/product-backlog.json", 4_000_000)
        except FileNotFoundError:
            return result
        ledger = json.loads(raw, object_pairs_hook=_unique)
        if not isinstance(ledger, dict) or "deliveries" not in ledger:
            raise ValueError("Invalid history")
        deliveries = _list(ledger, "deliveries")
        result["truncated"] = len(deliveries) > MAX_DELIVERIES
        findings, rework = _collect(root, deliveries, result, terms, files, matches)
    except (OSError, ValueError, RecursionError):
        result["warnings"].append("Project review history unavailable or incomplete.")
        return result
    best = []
    for name, items in (("findings", findings), ("rework", rework)):
        if files:
            items = [item for item in items
                     if any(item.get(key, {}).get("sha256") in matches
                            for key in ("source", "previousOpen", "priorReview"))]
        ranked = _rank(items, terms, bool(text.strip()), automatic and not files)
        if ranked:
            best.append(ranked[0])
        result[name] = [item for _, item in ranked[:MAX_FINDINGS]]
        result["truncated"] |= len(ranked) > MAX_FINDINGS
    if automatic and best:
        result["pointer"] = _pointer(max(best, key=lambda pair: pair[0])[1])
        if files:
            result["pointer"]["fileOverlapOnly"] = True
    return result


def reflect(root, text=""):
    if len(text) > 2000:
        raise ValueError("Reflection query exceeds its input limit.")
    root = Path(root).resolve(strict=True)
    result = dict(project=root.name, readOnly=True, advisoryOnly=True, benefitVerified=False,
                  lessons=[], registryAvailable=False, **project_history(root, text))
    try:
        import sqlite3
        from . import learning
    except ImportError:
        result["warnings"].append("Shared learning unavailable without SQLite.")
        return result
    try:
        cards = learning.project_lessons(learning.default_registry(), root, text)
        result["truncated"] |= cards.pop("truncated", False) or cards.get("moreLessons", False)
        result.update(cards)
        return learning._bounded(result, "lessons")
    except (OSError, ValueError, sqlite3.Error):
        result["warnings"].append("Project lessons unavailable. Review history is separate.")
    return result
