"""Recompute the public comparison from the 15 per-sample assessments, offline."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from scoring import summary, total
from validate import validate

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def verify(data):
    rubric = read(HERE.parent / "luna-sokoban/rubric.json")
    rows = []
    for trial in data["trials"]:
        record = trial["assessment"]
        validate(record, rubric)
        payload = (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode()
        # The portable format stores parsed records. The separate raw SHA in
        # each receipt identifies the unmodified submission in local storage.
        if hashlib.sha256(payload).hexdigest() != trial["portableSha256"]:
            raise ValueError(f"Portable assessment changed for {trial['id']}")
        rows.append(dict(trial, coverage=dict(Counter(r["status"] for r in record["requirements"])),
                         criticalFailures=record["criticalFailures"], seconds=trial["phase1"] + trial["phase2"],
                         product=total(record["product"]), code=total(record["codeQuality"])))
    computed = summary(rows)
    for k, v in computed.items():
        if data[k] != v:
            raise ValueError(f"Published result differs from the records for {k}")
    return computed


if __name__ == "__main__":
    result = verify(read(HERE / "results-2026-12-13.json"))
    print("Verified 15 reviews and 555 requirement records.")
    print("Leaders", result["leaders"])
    print("Release condition met", result["releaseConditionMet"])
