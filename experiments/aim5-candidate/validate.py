"""Offline check of the final-stage result shape, with the frozen scoring rules."""
import json
from pathlib import Path


def validate(record, rubric):
    expected = {r["id"]: r["dimension"] for r in rubric["requirementMatrix"] if r["phase"] == "phase2"}
    rows = record["requirements"]
    if {r["id"] for r in rows} != set(expected) or len(rows) != len(expected):
        raise ValueError("Check missing, extra or duplicated phase2 IDs")
    for item in rows + list(record["product"].values()) + list(record["codeQuality"].values()):
        if item["status"] not in rubric["statusValues"] or not item["evidence"] or "limitations" not in item:
            raise ValueError(f"Missing evidence, status or limitations for {item}")
        if item["status"] == "not_observed" and not item["limitations"]:
            raise ValueError("Explain unobserved evidence")
    unknown = {expected[r["id"]] for r in rows if r["status"] == "not_observed"}
    for kind, field in (("product", "phase2"), ("codeQuality", "codeQuality")):
        limits = {r["id"]: r["maximum"] for r in rubric[field]["dimensions"]}
        if set(record[kind]) != set(limits):
            raise ValueError(f"Expected IDs {list(limits)}")
        for key, row in record[kind].items():
            score = row["points"]
            if (key in unknown and score is not None) or (row["status"] == "not_observed") != (score is None):
                raise ValueError(f"{key} must keep unobserved scores null")
            if score is not None and (type(score) not in (int, float) or not 0 <= score <= limits[key]):
                raise ValueError(f"Score out of bounds {key}")
    for key in ("limitations", "criticalFailures"):
        if not isinstance(record[key], list) or not all(isinstance(s, str) and s.strip() for s in record[key]):
            raise ValueError(f"Expected a list of strings for {key}")


if __name__ == "__main__":
    validate(json.loads(Path("/workspace/assessment.json").read_bytes()),
             json.loads(Path("/input/rubric.json").read_bytes()))
    print("Validated phase2 assessment structure and score limits.")
