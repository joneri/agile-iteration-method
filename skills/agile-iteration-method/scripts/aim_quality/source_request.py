# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/source_request.py
"""Immutable original request text, separate from interpreted delivery criteria.

Host message identifiers and provenance kinds are declarations, not authenticated
human authority. Text and references are data; this module never follows links,
fetches messages, infers approval, or evaluates semantic completeness.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import stat
import tempfile
from pathlib import Path

from .files import read_evidence


MAX_RECORD_BYTES = 262_144
MAX_TEXT_CHARS = 65_536
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(value, names, label):
    _need(isinstance(value, dict) and set(value) == set(names),
          label + " has missing or unsupported fields.")


def _text(value, label, maximum=MAX_TEXT_CHARS, *, identifier=False):
    _need(isinstance(value, str) and bool(value.strip()) and len(value) <= maximum,
          label + " must be bounded nonempty text.")
    if identifier:
        _need(value == value.strip() and not any(ord(c) < 32 or ord(c) == 127 for c in value),
              label + " must not contain surrounding whitespace or controls.")
    return value


def _identifier(value, label):
    _need(isinstance(value, str) and _ID.fullmatch(value) is not None,
          label + " must be a bounded stable identifier.")
    return value


def _array(value, label, minimum, maximum):
    _need(isinstance(value, list) and minimum <= len(value) <= maximum,
          label + " has an invalid number of entries.")
    return value


def _payload(value):
    try:
        payload = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                              allow_nan=False) + "\n").encode("utf-8")
    except (ValueError, TypeError, RecursionError) as exc:
        raise ValueError("Source request must be bounded UTF-8 JSON.") from exc
    _need(len(payload) <= MAX_RECORD_BYTES, "Source request exceeds the bounded record size.")
    return payload


def validate_record(record):
    """Validate supplied declarations without rewriting original message text."""
    _fields(record, ("version", "request", "references", "decisiveOutcomes", "nonGoals"),
            "Source request")
    _need(type(record["version"]) is int and record["version"] == 1,
          "Source request version must be integer 1.")
    _payload(record)  # Bound the record before traversing its collections.
    messages = [record["request"], *_array(record["references"], "Request references", 0, MAX_RECORD_BYTES)]
    seen = set()
    for index, message in enumerate(messages):
        _fields(message, ("kind", "threadId", "messageId", "text"), "Source message")
        _need(isinstance(message["kind"], str) and message["kind"] in (
              {"user"} if index == 0 else {"user", "assistant-proposal", "context"}),
              "Original request must be a user message; reference kind must be explicit.")
        identity = tuple(_text(message[k], "Source " + k, 256, identifier=True)
                         for k in ("threadId", "messageId"))
        _need(identity not in seen, "Duplicate or conflicting source message identity.")
        seen.add(identity)
        _text(message["text"], "Original source message")
    outcomes = _array(record["decisiveOutcomes"], "Decisive outcomes", 1, MAX_RECORD_BYTES)
    seen = set()
    for outcome in outcomes:
        _fields(outcome, ("id", "text"), "Decisive outcome")
        _identifier(outcome["id"], "Outcome ID")
        _need(outcome["id"] not in seen, "Duplicate decisive outcome ID.")
        seen.add(outcome["id"])
        _text(outcome["text"], "Interpreted decisive outcome", 4096)
    for item in _array(record["nonGoals"], "Non-goals", 0, MAX_RECORD_BYTES):
        _text(item, "Non-goal", 4096)
    _payload(record)
    return copy.deepcopy(record)


def _reference(reference):
    _fields(reference, ("path", "sha256"), "Source-request reference")
    sha = reference["sha256"]
    _need(isinstance(sha, str) and _SHA.fullmatch(sha) is not None,
          "Source-request reference needs a lowercase SHA-256.")
    _need(reference["path"] == ".aim/request-" + sha + ".json",
          "Source request must use its immutable publication path.")
    return copy.deepcopy(reference)


def _read(repo, reference, read_reference=None):
    reference = _reference(reference)
    payload = (read_evidence(Path(repo).resolve(), reference["path"], MAX_RECORD_BYTES)
               if read_reference is None else read_reference(reference))
    _need(isinstance(payload, bytes) and len(payload) <= MAX_RECORD_BYTES,
          "Source-request reader must return bounded verified bytes.")
    _need(hashlib.sha256(payload).hexdigest() == reference["sha256"],
          "Original source request changed.")
    def pairs(items):
        result = {}
        for key, value in items:
            _need(key not in result, "Source request contains duplicate JSON keys.")
            result[key] = value
        return result
    try:
        return validate_record(json.loads(payload, object_pairs_hook=pairs))
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Source request is not bounded UTF-8 JSON.") from exc


def _directory_identity(path):
    metadata = path.lstat()
    _need(stat.S_ISDIR(metadata.st_mode) and not stat.S_ISLNK(metadata.st_mode)
          and not getattr(metadata, "st_file_attributes", 0) & 1024,
          "Unsafe source-request publication directory.")
    return metadata.st_dev, metadata.st_ino, metadata.st_mode


def read_record(repo, reference, read_reference=None):
    """Read and validate the actual structured original, not only its digest.

    Consumers such as deferral handling need this check without having a Story
    mapping yet. Opaque evidence is not an original-request declaration even
    when its content address is correct.
    """
    return _read(repo, reference, read_reference)


def publish(repo, record):
    """Save one content-addressed source record, never replacing an old version.

    No ledger or acceptance state is created. Identical retry verifies and reuses
    the existing artifact; an existing symlink or changed artifact is rejected.
    """
    payload = _payload(validate_record(record))
    repo = Path(repo).resolve()
    _need(repo.is_dir(), "Source-request repository must exist.")
    aim = repo / ".aim"
    aim.mkdir(exist_ok=True)
    before = _directory_identity(aim)
    sha = hashlib.sha256(payload).hexdigest()
    reference = dict(path=".aim/request-" + sha + ".json", sha256=sha)
    descriptor, temporary = tempfile.mkstemp(prefix=".request-", dir=aim)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        _need(_directory_identity(aim) == before, "Source-request directory changed during publication.")
        try:
            os.link(temporary, repo / reference["path"])
        except FileExistsError:
            pass
        _read(repo, reference)
        _need(_directory_identity(aim) == before, "Source-request directory changed during publication.")
        return reference
    finally:
        os.unlink(temporary)


def _coverage(record, mapping, stories):
    _need(isinstance(stories, list) and bool(stories), "Source context requires selected Stories.")
    selected, story_ids = set(), set()
    for story in stories:
        _need(isinstance(story, dict), "Invalid source-context Story.")
        identifier = _identifier(story.get("id"), "Story ID")
        _need(identifier not in story_ids, "Duplicate source-context Story.")
        story_ids.add(identifier)
        criteria = _array(story.get("acceptanceCriteria"), "Selected acceptance criteria", 1, MAX_RECORD_BYTES)
        local = set()
        for criterion in criteria:
            _need(isinstance(criterion, dict), "Invalid selected criterion.")
            cid = _identifier(criterion.get("id"), "Criterion ID")
            _need(cid not in local, "Duplicate selected criterion.")
            local.add(cid)
            selected.add(identifier + "/" + cid)
    outcomes = {o["id"] for o in record["decisiveOutcomes"]}
    _need(isinstance(mapping, dict) and set(mapping) == outcomes,
          "Every original decisive outcome must have exactly one coverage entry.")
    covered = set()
    for values in mapping.values():
        _array(values, "Outcome criterion coverage", 1, len(selected))
        _need(all(isinstance(v, str) for v in values) and len(values) == len(set(values))
              and set(values) <= selected, "Outcome coverage must name unique selected Story/criterion IDs.")
        covered.update(values)
    _need(covered == selected, "Selected criteria have no original-outcome coverage.")


def bind_context(repo, context, stories, *, bind_reference, read_reference):
    """Bind declared outcome coverage to exact original text, not its substitute."""
    _fields(context, ("sourceRequest", "outcomeCriteria"), "Request context")
    reference = _reference(context["sourceRequest"])
    bound = bind_reference(reference)
    _need(bound == reference, "Source-request binder cannot substitute a reference.")
    record = _read(repo, reference, read_reference)
    _coverage(record, context["outcomeCriteria"], stories)
    return dict(version=1, sourceRequest=reference,
                outcomeCriteria=copy.deepcopy(context["outcomeCriteria"]),
                decisiveOutcomes=copy.deepcopy(record["decisiveOutcomes"]))


def read_context(repo, delivery, read_reference=None):
    """Return original source for a bound delivery; old frozen records stay old."""
    _need(isinstance(delivery, dict), "Source context requires a delivery object.")
    context = delivery.get("requestContext")
    if context is None:
        return None
    _fields(context, ("version", "sourceRequest", "outcomeCriteria", "decisiveOutcomes"),
            "Bound request context")
    _need(type(context["version"]) is int and context["version"] == 1,
          "Unsupported bound request-context version.")
    record = _read(repo, context["sourceRequest"], read_reference)
    _need(context["decisiveOutcomes"] == record["decisiveOutcomes"],
          "Bound decisive outcomes changed from the original source record.")
    _coverage(record, context["outcomeCriteria"], delivery.get("stories"))
    return record


def verify_projected_request(repo, delivery, record):
    """Compare the already-loaded projection with the original publication bytes."""
    reference = _reference(delivery["requestContext"]["sourceRequest"])
    payload = _payload(record)
    if hashlib.sha256(payload).hexdigest() != reference["sha256"]:
        # Older valid publications may use a different JSON layout.
        _need(payload == _payload(read_context(repo, delivery)),
              "Projected original request differs from the approved source.")
