# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/task_simulation.py
"""Offline exercise of the same assignment queue and adapter used by a host."""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

from .model_pool import _need, digest
from .task_queue import drive, execute, plan_tasks


def fixture(size):
    _need(
        type(size) is int and size in (1, 4, 6, 24, 96), "Choose 1, 4, 6, 24 or 96 simulated assignments."
    )

    def leaf(n, deps=()):
        return dict(
            id=f"t{n}",
            goal=f"Produce sample {n}",
            checks=[f"Check sample {n}"],
            writes=[f"out-{n}.txt"],
            reads=[f"out-{i}.txt" for i in deps],
            dependsOn=[f"t{i}" for i in deps],
        )

    if size == 4:
        nodes = [leaf(1), leaf(2), leaf(3, [1]), leaf(4, [2, 3])]
    else:
        nodes = []
        for i in range(6):
            parts = []
            for j in range(4):
                first = (i * 4 + j) * 4 + 1
                children = [
                    leaf(first),
                    leaf(first + 1, [first]),
                    leaf(first + 2, [first + 1]),
                    leaf(first + 3, [first + 2]),
                ]
                parts.append(dict(id=f"p{i}-{j}", goal=f"Check section {i}-{j}", children=children))
            nodes.append(dict(id=f"a{i}", goal=f"Check area {i}", children=parts))
    choices = ["whole", "area", "part", "unit"]
    profile = {1: "whole", 6: "area", 4: "area", 24: "part", 96: "unit"}[size]
    return dict(
        id="simulation",
        storyId="US-SIMULATION",
        tree=dict(id="root", goal="Check all samples", children=nodes),
        profiles={k: dict(depth=i, reserve=2) for i, k in enumerate(choices)},
        modelPool=dict(
            version=1,
            choices=[dict(id=k, model="sim-" + k, reasoningEffort="test") for k in choices],
            budget=dict(maxStarts=3 * size + 1, costLimit=dict(unit="simulated", amount=10 * size + 5)),
        ),
        route=[profile, profile, "whole"],
        maxWorkers=4,
        reviewReserve=1,
        integrationCheck="Verify the complete set of samples and every consumed input.",
    )


def simulate(size, faults=False):
    _need(type(faults) is bool, "faults must be boolean.")
    plan = fixture(size)
    jobs = plan_tasks(plan)
    _need(not faults or size > 1, "Fault injection requires at least two assignments.")
    first, second = jobs[0]["id"], jobs[min(1, len(jobs) - 1)]["id"]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        execute(root, dict(action="create", id=plan["id"], plan=plan))
        started = time.monotonic()

        def worker(job):
            session = "sim-" + job["ticket"]
            if faults and job["id"] == first and job["attempt"] == 1:
                return dict(action="stop", session=session, reason="early task_complete", cost=1)
            for path in job["writes"]:
                # The independent checker computes expected content from the file name.
                value = int(path[4:-4])
                if faults and job["id"] == first and job["attempt"] == 2:
                    value = -1
                # Local consumers parse numbers. The combined line format also needs a delimiter.
                bad_join = faults and job["id"] == second and job["attempt"] == 1
                (root / path).write_text(
                    str(value**2 if value >= 0 else value) + ("" if bad_join else "\n")
                )
            return dict(action="submit", choice=job["choice"], session=session, cost=1)

        def review(item):
            final = "id" not in item
            if final:
                paths = [p for job in jobs for p in job["writes"]]
                lines = "".join((root / p).read_text() for p in paths)
                if lines != "".join(str(int(p[4:-4]) ** 2) + "\n" for p in paths):
                    return dict(action="rework", task=second, reason="Missing record delimiter", cost=1)
            targets = jobs if final else [item]
            for target in targets:
                for path in target.get("writes", target.get("outputs", {})):
                    if (root / path).read_text().strip() != str(int(path[4:-4]) ** 2):
                        return dict(action="reject", reason="wrong output", cost=1)
            proof = dict(
                ticket=item["ticket"],
                snapshot=item["snapshot"],
                reviewer="sim-checker",
                checks={
                    key: dict(passed=True, observation="Recomputed the expected sample values on disk.")
                    for key in item["checks"]
                },
            )
            name = digest(proof) + ".json"
            (root / name).write_text(json.dumps(proof))
            return dict(action="integrate" if final else "verify", proof=name, cost=1)

        reply = drive(root, plan["id"], slots=4, worker=worker, review=review)
        return dict(
            reply, simulation=True, modelCalls=0, elapsedSeconds=round(time.monotonic() - started, 3)
        )
