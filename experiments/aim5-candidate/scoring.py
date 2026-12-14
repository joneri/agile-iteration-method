"""Descriptive decision for the five arms. Never combine product and code."""
from collections import Counter
from statistics import median

METHODS = {"aim": "AIM 4.9", "bare": "Ren Codex", "pocock": "Pocock",
           "superpowers": "Superpowers", "candidate": "AIM-kandidaten"}


def total(scores):
    points = [v["points"] for v in scores.values()]
    return None if not points or None in points else sum(points)


def summary(rows):
    if len(rows) != 15 or len({r["id"] for r in rows}) != 15:
        raise ValueError("Expected 15 distinct attempts")
    if len({r["judge"] for r in rows}) != 15 or not all(r["judge"] for r in rows):
        raise ValueError("Each sample needs a different judge session")
    groups = {}
    for key in METHODS:
        group = [r for r in rows if r["method"] == key]
        if sorted(r["repeat"] for r in group) != [1, 2, 3]:
            raise ValueError("Missing or repeated assigned attempt")
        issues = [r["id"] for r in group if r["issues"] or sum(r["coverage"].values()) != 37
                  or r["coverage"].get("not_observed", 0) or r["code"] is None or r["product"] is None]
        stats = {"incomplete": issues, "critical": sum(len(r["criticalFailures"]) for r in group),
                 "coverage": dict(sum((Counter(r["coverage"]) for r in group), Counter()))}
        for metric in ("product", "code", "seconds", "tokens"):
            vals = [r[metric] for r in group if r[metric] is not None]
            stats[metric] = {"values": vals, "median": median(vals) if len(vals) == 3 else None}
        groups[key] = stats
    gaps = [item for g in groups.values() for item in g["incomplete"]]
    leads = {}
    for metric in ("product", "code"):
        scores = {k: g[metric]["median"] for k, g in groups.items()}
        leads[metric] = [] if None in scores.values() else [k for k, n in scores.items() if n == max(scores.values())]
    candidate = groups["candidate"]
    win = not gaps and candidate["critical"] == 0 and all(x == ["candidate"] for x in leads.values())
    return dict(groups=groups, coverageGaps=gaps, leaders=leads, releaseConditionMet=win)
