# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/task_queue.py
"""Durable, independently verified assignments under one Story. No model or command launcher."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
import unicodedata
from graphlib import TopologicalSorter
from pathlib import Path
from uuid import uuid4

from aim_runtime_lock import runtime_lock
from .delegation import _overlap, _scope
from .files import authoritative, fingerprint, read_evidence
from .model_pool import _amount, _display, _need, _text, digest, validate_pool

MAX_STATE = 16_000_000


def _keys(value, required, optional=()):
    _need(
        isinstance(value, dict) and set(required) <= value.keys() <= set(required) | set(optional),
        "Expected " + ", ".join(required) + " and only documented options.",
    )


def _name(value):
    _need(
        isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", value),
        "Supply a bounded, portable identifier.",
    )
    return value


def _path_key(path):
    return unicodedata.normalize("NFC", path.casefold())


def _paths(values):
    _need(isinstance(values, list), "Supply a list of file paths.")
    for path in values:
        _scope(path)
        _need(
            path.split("/")[0].casefold() not in (".git", ".aim"), "Runtime files are outside task scope."
        )
    _need(len(set(values)) == len(values), "Duplicate path.")
    return values


def plan_tasks(spec):
    """Cut a semantic tree at the requested model depth, preserving every leaf check."""
    _keys(
        spec,
        (
            "id",
            "storyId",
            "tree",
            "modelPool",
            "route",
            "profiles",
            "maxWorkers",
            "integrationCheck",
            "reviewReserve",
        ),
    )
    _name(spec["id"])
    _name(spec["storyId"])
    _text(spec["integrationCheck"], "integrationCheck")
    pool = validate_pool(spec["modelPool"])
    _need("costLimit" in pool["budget"], "Supply a shared cost allowance.")
    _amount(spec["reviewReserve"])
    _need(type(spec["maxWorkers"]) is int and 1 <= spec["maxWorkers"] <= 128, "Invalid worker limit.")
    choices = {c["id"] for c in pool["choices"]}
    profiles, route = spec["profiles"], spec["route"]
    _need(isinstance(profiles, dict) and set(profiles) == choices, "Profile each approved choice.")
    _need(
        isinstance(route, list)
        and 1 <= len(route) <= 32
        and all(isinstance(k, str) and k in choices for k in route),
        "Use a bounded approved attempt route.",
    )
    for profile in profiles.values():
        _keys(profile, ("depth", "reserve"))
        _need(type(profile["depth"]) is int and 0 <= profile["depth"] <= 12, "Invalid depth.")
        _need(_amount(profile["reserve"]) > 0, "Reserve a positive amount per start.")
    depth = profiles[route[0]]["depth"]
    nodes, leaves, owners, jobs = {}, {}, {}, {}

    def visit(node, level, owner=None):
        _need(level <= 12 and len(nodes) < 1024, "Task tree too large.")
        group = isinstance(node, dict) and "children" in node
        if group:
            _keys(node, ("id", "goal", "children"))
        else:
            _keys(node, ("id", "goal", "checks", "writes"), ("reads", "dependsOn"))
        key = _name(node["id"])
        _text(node["goal"], "goal")
        _need(key not in nodes, "Duplicate task ID.")
        nodes[key] = node
        if owner is None and (level == depth or not group):
            owner = key
            jobs[key] = dict(id=key, goal=node["goal"], checks={}, reads=[], writes=[], dependsOn=[])
        if group:
            _need(isinstance(node["children"], list) and node["children"], "Empty group.")
            for child in node["children"]:
                visit(child, level + 1, owner)
            return
        leaves[key], owners[key] = node, owner
        job = jobs[owner]
        _need(isinstance(node["checks"], list) and node["checks"], "Each leaf needs acceptance checks.")
        for i, check in enumerate(node["checks"], 1):
            _text(check, "check")
            job["checks"][f"{key}/{i}"] = dict(goal=node["goal"], expected=check)
        for field in ("reads", "writes"):
            job[field].extend(_paths(node.get(field, [])))
        _need(node["writes"], "Each task must produce a file, including read-only investigations.")
        deps = node.get("dependsOn", [])
        _need(
            isinstance(deps, list)
            and all(isinstance(k, str) for k in deps)
            and len(deps) == len(set(deps)),
            "Invalid dependencies.",
        )

    visit(spec["tree"], 0)
    edges = {k: node.get("dependsOn", []) for k, node in leaves.items()}
    for key, deps in edges.items():
        for dep in deps:
            _need(dep in leaves, "A prerequisite must name a leaf.")
            if owners[key] != owners[dep]:
                jobs[owners[key]]["dependsOn"].append(owners[dep])
    list(TopologicalSorter(edges).static_order())
    writers = {}
    for key, job in jobs.items():
        job["writes"] = sorted(set(job["writes"]))
        for path in job["writes"]:
            _need(
                not any(_overlap(_path_key(path), _path_key(old)) for old in writers),
                "Give each shared file one owner or group the changes together.",
            )
            writers[path] = key
    for key, job in jobs.items():
        job["reads"] = sorted(set(job["reads"]) - set(job["writes"]))
        for path in job["reads"]:
            for output, parent in writers.items():
                if _overlap(_path_key(path), _path_key(output)):
                    _need(path == output, "Use the exact path of the producer output.")
                    job["dependsOn"].append(parent)
        job["dependsOn"] = sorted(set(job["dependsOn"]))
    order = TopologicalSorter({k: j["dependsOn"] for k, j in jobs.items()}).static_order()
    return [jobs[k] for k in order]


def _check_files(repo, paths):
    for name in paths:
        path = repo
        for component in Path(name).parts:
            path = path / component
            _need(not path.is_symlink(), "Assignment path traverses a symbolic link.")
        if path.exists():
            _need(path.is_file() and path.stat().st_nlink == 1,
                  "Assignment path must be a regular file without hard links.")


def _snapshot(repo, paths):
    _check_files(repo, paths)
    return {path: fingerprint(repo, path)["sha256"] for path in paths}


def _current(repo, files):
    try:
        return _snapshot(repo, files) == files
    except (OSError, ValueError):
        return False


def _proof(repo, path, pending, workers):
    """Only the trusted host supplies observations. Never run commands from a receipt."""
    _paths([path])
    _check_files(repo, [path])
    raw = read_evidence(repo, path)
    proof = json.loads(raw)
    _keys(proof, ("ticket", "snapshot", "checks", "reviewer"))
    _text(proof["reviewer"], "Independent reviewer")
    _need(proof["reviewer"] not in workers, "An independent check is required.")
    _need(all(proof[k] == pending[k] for k in ("ticket", "snapshot")), "Stale observation.")
    _need(
        isinstance(proof["checks"], dict)
        and proof["checks"].keys() == pending["checks"].keys()
        and all(
            isinstance(v, dict) and set(v) == {"passed", "observation"} and v["passed"] is True
            for v in proof["checks"].values()
        ),
        "Missing or failing checks.",
    )
    for case in proof["checks"].values():
        _text(case["observation"], "Observed behavior")
    return {path: hashlib.sha256(raw).hexdigest()}, proof["reviewer"]


def _write(path, state):
    raw = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode()
    _need(len(raw) <= MAX_STATE, "Task queue state exceeds the local limit.")
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


class Queue:
    def __init__(self, repo, state):
        self.repo, self.state = repo, state
        self.plan = state["plan"]
        self.jobs = {j["id"]: j for j in plan_tasks(self.plan)}
        self.pool = self.plan["modelPool"]
        self.limit = self.pool["budget"]["costLimit"]
        self.attempts = state["attempts"]
        self.history = state["reviews"]
        self.latest = {a["task"]: a for a in self.attempts}
        self.workers = {a["session"] for a in self.attempts if "session" in a}
        self.occupied = []
        self.refresh()

    def refresh(self):
        # Topological order propagates stale evidence only to affected consumers.
        self.valid = {}
        for key, job in self.jobs.items():
            a = self.latest.get(key)
            if not a or a["status"] not in ("running", "pending", "verified"):
                continue
            if (
                any(self.valid.get(k) != token for k, token in a["parents"].items())
                or not _current(self.repo, a["inputs"])
                or not _current(self.repo, a.get("outputs", {}))
                or not _current(self.repo, a.get("proof", {}))
            ):
                if a["status"] == "running":
                    a["obsolete"] = True  # hold its slot until the host confirms stop
                else:
                    a["status"] = "stale"
            if a["status"] == "verified":
                self.valid[key] = a["ticket"]
        self.integration = None
        self.integrated = False
        if len(self.valid) == len(self.jobs):
            snapshot = digest([self.state["profile"], self.valid])
            self.integration = dict(
                ticket="integration-" + snapshot,
                snapshot=snapshot,
                results={key: self.latest[key]["outputs"] for key in self.valid},
                checks={"integration": self.plan["integrationCheck"]},
            )
            if self.history and self.history[-1]["snapshot"] == snapshot:
                last = self.history[-1]
                self.integrated = last["passed"] and _current(self.repo, last["proof"])

    def cost(self):
        return (
            sum(map(_amount, self.state["overhead"].values()))
            + sum(_amount(a.get("cost", 0)) + _amount(a.get("reviewCost", 0)) for a in self.attempts)
            + sum(_amount(r["cost"]) for r in self.history)
        )

    def reserved(self):
        reserve = _amount(self.plan["reviewReserve"])
        total = reserve if not self.integrated else 0
        for a in self.latest.values():
            if a["status"] == "running":
                total += _amount(self.plan["profiles"][a["choice"]["id"]]["reserve"])
            if a["status"] in ("pending", "running"):
                total += reserve
        return total

    def pending(self, a):
        job = self.jobs[a["task"]]
        return dict(
            id=a["task"],
            ticket=a["ticket"],
            snapshot=a["snapshot"],
            checks=job["checks"],
            inputs=a["inputs"],
            outputs=a["outputs"],
        )

    def eligibility(self, key):
        job, prev = self.jobs[key], self.latest.get(key)
        if prev and prev["status"] in ("blocked", "pending", "verified", "running"):
            return prev["status"]
        if any(
            a["status"] == "running" and set(job["writes"]).intersection(a["inputs"])
            for a in self.latest.values()
        ):
            return "waiting"
        for other in self.occupied:
            if any(
                _overlap(_path_key(x), _path_key(y))
                for left, right in (
                    (job["writes"], other["writes"] + other["reads"]),
                    (job["reads"], other["writes"]),
                )
                for x in left
                for y in right
            ):
                return "occupied"
        if not all(k in self.valid for k in job["dependsOn"]):
            return "waiting"
        n = prev["number"] if prev else 0
        if n >= len(self.plan["route"]):
            return "escalate"
        profile = self.plan["profiles"][self.plan["route"][n]]
        available = _amount(self.limit["amount"]) - self.cost() - self.reserved()
        if len(self.attempts) >= self.pool["budget"]["maxStarts"] or available < _amount(
            profile["reserve"]
        ) + _amount(self.plan["reviewReserve"]):
            return "budget"
        return "ready"

    def claim(self, slots):
        _need(type(slots) is int and slots >= 0, "Supply available authorized slots.")
        running = sum(a["status"] == "running" for a in self.latest.values())
        capacity = min(slots, self.plan["maxWorkers"] - running)
        assignments = []
        for key, job in self.jobs.items():
            if len(assignments) >= capacity:
                break
            if self.eligibility(key) != "ready":
                continue
            try:
                _check_files(self.repo, job["writes"])
                inputs = _snapshot(self.repo, job["reads"])
            except (OSError, ValueError):
                continue
            number = self.latest.get(key, {}).get("number", 0) + 1
            alias = self.plan["route"][number - 1]
            choice = next(c for c in self.pool["choices"] if c["id"] == alias)
            a = dict(
                task=key,
                ticket=uuid4().hex,
                number=number,
                status="running",
                inputs=inputs,
                choice=choice,
                started=time.time(),
                parents={k: self.valid[k] for k in job["dependsOn"]},
            )
            previous = self.latest.get(key, {})
            self.attempts.append(a)
            self.latest[key] = a
            assignments.append(
                dict(
                    job,
                    feedback=previous.get("reason"),
                    ticket=a["ticket"],
                    attempt=number,
                    choice=choice,
                    storyId=self.plan["storyId"],
                    inputs=inputs,
                    reserve=self.plan["profiles"][alias]["reserve"],
                    unit=self.limit["unit"],
                )
            )
        self.state["peak"] = max(self.state["peak"], running + len(assignments))
        return assignments

    def stale_assessment(self, action, data, snapshot):
        """Charge a driver callback on changed files without applying its verdict."""
        if action in ("integrate", "rework"):
            if self.integration or data["ticket"] != "integration-" + snapshot:
                return False
            _amount(data["cost"])
            self.history.append(dict(snapshot=snapshot, cost=data["cost"], passed=False,
                                     stale=True, at=time.time()))
            return True
        if action not in ("verify", "reject"):
            return False
        attempt = next((a for a in self.attempts if a["ticket"] == data["ticket"]), None)
        if (not attempt or attempt["status"] != "stale" or "reviewCost" in attempt
                or attempt["snapshot"] != snapshot):
            return False
        _amount(data["cost"])
        attempt.update(reviewCost=data["cost"], reviewed=time.time())
        return True

    def event(self, action, data):
        if action == "overhead":
            _keys(data, ("eventId", "cost"))
            _amount(data["cost"])
            key = _name(data["eventId"])
            _need(
                self.state["overhead"].setdefault(key, data["cost"]) == data["cost"],
                "Conflicting cost entry.",
            )
            return
        if action == "unblock":
            _keys(data, ("task", "ticket"))
            a = self.latest.get(_name(data["task"]))
            _need(a and a["status"] == "blocked", "Task is not blocked.")
            _need(a["ticket"] == data["ticket"], "Stale unblock ticket.")
            a["status"] = "released"
            a["releasedAt"] = time.time()
            return
        _amount(data["cost"])
        if action in ("integrate", "rework"):
            check = self.integration
            _need(
                check and not self.integrated and data["ticket"] == check["ticket"],
                "No matching integration.",
            )
            record = dict(
                snapshot=check["snapshot"], cost=data["cost"], passed=action == "integrate", at=time.time()
            )
            if action == "integrate":
                _keys(data, ("proof", "cost", "ticket"))
                record["proof"], record["reviewer"] = _proof(self.repo, data["proof"], check, self.workers)
            else:
                _keys(data, ("task", "reason", "cost", "ticket"))
                _text(data["reason"], "reason")
                a = self.latest[_name(data["task"])]
                a.update(status="rework", reason=data["reason"])
                record.update(task=a["task"], reason=data["reason"])
            self.history.append(record)
            return
        a = next((x for x in self.latest.values() if x["ticket"] == data["ticket"]), None)
        _need(a, "Unknown or superseded assignment ticket.")
        if action in ("submit", "stop"):
            _need(a["status"] == "running", "Attempt already stopped.")
            _text(data["session"], "session", 128)
            _need(
                data["session"] not in self.workers
                and not any(r.get("reviewer") == data["session"] for r in self.attempts + self.history),
                "A new independent worker session is required.",
            )
            a.update(session=data["session"], cost=data["cost"], stopped=time.time())
            if action == "stop":
                _keys(data, ("ticket", "session", "cost", "reason"), ("blocked",))
                _text(data["reason"], "stop reason")
                _need(type(data.get("blocked", False)) is bool, "Invalid blocked flag.")
                a.update(status="blocked" if data.get("blocked") else "failed", reason=data["reason"])
                return
            _keys(data, ("ticket", "session", "cost", "choice"))
            if a.get("obsolete") or data["choice"] != a["choice"]:
                a.update(status="failed", reason="Stale inputs or wrong model/effort.")
                return
            try:
                paths = self.jobs[a["task"]]["writes"]
                a["outputs"] = _snapshot(self.repo, paths)
            except (OSError, ValueError):
                a.update(status="failed", reason="Missing or unsafe output.")
                return
            a.update(
                status="pending",
                snapshot=digest(
                    [self.state["profile"], a["ticket"], a["inputs"], a["outputs"], a["parents"]]
                ),
            )
        elif action in ("verify", "reject"):
            _need(a["status"] == "pending", "Only a current submitted attempt can be assessed.")
            a.update(reviewCost=data["cost"], reviewed=time.time())
            if action == "reject":
                _keys(data, ("ticket", "reason", "cost"))
                _text(data["reason"], "reason")
                a.update(status="failed", reason=data["reason"])
            else:
                _keys(data, ("ticket", "proof", "cost"))
                a["proof"], a["reviewer"] = _proof(self.repo, data["proof"], self.pending(a), self.workers)
                a["status"] = "verified"
        else:
            raise ValueError("Unknown assignment operation.")

    def status(self):
        running = [a for a in self.latest.values() if a["status"] == "running"]
        pending = [self.pending(a) for a in self.latest.values() if a["status"] == "pending"]
        states = {k: self.eligibility(k) for k in self.jobs}
        for key, status in states.items():
            if status == "ready":
                try:
                    _check_files(self.repo, self.jobs[key]["writes"])
                    _snapshot(self.repo, self.jobs[key]["reads"])
                except (OSError, ValueError):
                    states[key] = "missing_input"
        total = self.cost()
        return dict(
            storyId=self.plan["storyId"],
            verifiedChecks=sum(len(self.jobs[k]["checks"]) for k in self.valid),
            totalChecks=sum(len(j["checks"]) for j in self.jobs.values()),
            coordinationCost=_display(sum(map(_amount, self.state["overhead"].values()))),
            reviewCost=_display(
                sum(_amount(a.get("reviewCost", 0)) for a in self.attempts)
                + sum(_amount(r["cost"]) for r in self.history)
            ),
            workerCost=_display(sum(_amount(a.get("cost", 0)) for a in self.attempts)),
            profile=self.state["profile"],
            states=states,
            total=len(states),
            verified=len(self.valid),
            running=running,
            pending=pending,
            integration=None if self.integrated else self.integration,
            integrated=self.integrated,
            starts=len(self.attempts),
            sessions=len(self.workers),
            peak=self.state["peak"],
            retries=len(self.attempts) - len(self.latest),
            escalations=sum(a["choice"]["id"] != self.plan["route"][0] for a in self.attempts),
            integrationFailures=sum(not r["passed"] and not r.get("stale") for r in self.history),
            cost=_display(total),
            costPerVerified=str(total / len(self.valid)) if self.valid else None,
            reserved=_display(self.reserved()),
            unit=self.limit["unit"],
            overBudget=total > _amount(self.limit["amount"]),
            budgetHold=total + self.reserved() > _amount(self.limit["amount"]),
            authorityGranted=False,
        )


def _check_story(repo, state, creating):
    """Bind a local card at creation. Ordinary delivery activities retain their own scheduler."""
    if not (repo / ".aim/product-backlog.json").exists():
        _need("storyScope" not in state, "Missing product backlog.")
        return
    from aim_stories import load
    from .story_work import owners, check_reconciled

    story_id = state["plan"]["storyId"]
    _need(story_id == state["plan"]["id"], "Use the Story ID for this queue.")
    document, _ = load(repo, check_evidence=False)
    stories = {s["id"]: s for s in document["stories"]}
    story = stories.get(story_id)
    _need(story and story["status"] == "in_progress", "Select a Story in In Progress.")
    _need(
        story_id not in owners(document), "Keep existing delivery assignments in their approved scheduler."
    )
    check_reconciled(document, [story_id])
    _need(
        all(stories[k]["status"] == "done" for k in story.get("dependsOn", [])), "Unfinished prerequisite."
    )
    scope = digest([story_id, story["revision"], story["acceptanceCriteria"]])
    if creating:
        state["storyScope"] = scope
    _need(scope == state.get("storyScope"), "Story scope changed. Reassess the work.")
    return document


def require_integrated(repo, ids):
    """Called under the Story ledger lock before Review or Done."""
    folder = repo / ".aim/assignments"
    _need(not folder.is_symlink(), "Unsafe assignment directory.")
    if not folder.exists():
        return
    for key in ids:
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", key):
            continue
        path = folder / (key + ".json")
        if path.is_file() or path.is_symlink():
            state = _load(repo, path, key)
            if "storyScope" in state:
                from aim_stories import load

                document, _ = load(repo, check_evidence=False)
                story = next((s for s in document["stories"] if s["id"] == key), None)
                _need(
                    story
                    and state["storyScope"]
                    == digest([key, story["revision"], story["acceptanceCriteria"]]),
                    "Story scope changed since assignment.",
                )
                _need(
                    Queue(repo, state).integrated, "Complete assignment integration for " + key + " first."
                )


def _load(repo, path, key):
    state = json.loads(read_evidence(repo, path.relative_to(repo).as_posix(), MAX_STATE))
    _need(state["profile"] == digest(state["plan"]) and state["plan"]["id"] == key, "Plan changed.")
    return state


def assignment_states(repo, exclude=None):
    folder = Path(repo) / ".aim/assignments"
    _need(not folder.parent.is_symlink() and not folder.is_symlink(), "Unsafe assignment directory.")
    for path in folder.glob("*.json"):
        if path != exclude:
            yield _load(Path(repo), path, path.stem)


def assignment_claims(repo, document, exclude=None):
    """Expose exact active read/write sets to both schedulers under the Story lock."""
    protected = {s["id"] for s in document.get("stories", []) if s["status"] in ("in_progress", "review")}
    for state in assignment_states(repo, exclude):
        key = state["plan"]["id"]
        queue = Queue(Path(repo), state)
        for job in queue.jobs.values():
            status = queue.latest.get(job["id"], {}).get("status")
            if status in ("running", "pending"):
                yield key, dict(id=job["id"], kind="write", paths=job["writes"])
                yield key, dict(id=job["id"], kind="read", paths=job["reads"])
            elif status == "verified" and key in protected:
                yield key, dict(id=job["id"], kind="read", paths=job["writes"] + job["reads"])


def concurrent_outputs(repo, start, changed):
    """Account only for exact files reserved now or returned since the baseline."""
    for state in assignment_states(repo):
        jobs = {job["id"]: job for job in plan_tasks(state["plan"])}
        for attempt in state["attempts"]:
            if attempt["status"] == "running":
                yield from jobs[attempt["task"]]["writes"]
            elif attempt.get("stopped", 0) >= start:
                for name, expected in attempt.get("outputs", {}).items():
                    if name in changed and _current(Path(repo), {name: expected}):
                        yield name


def _all_claims(repo, document, path=None):
    from .deferral import active_deliveries
    from .graph import _claims

    yield from assignment_claims(repo, document, path)
    for delivery in active_deliveries(document):
        yield from ((delivery["id"], task) for task in _claims(delivery))


def _occupied(repo, document, path):
    for _, claim in _all_claims(repo, document, path):
        writes = claim["kind"] == "write"
        yield dict(writes=claim["paths"] if writes else [], reads=[] if writes else claim["paths"])


def assignment_stories(repo, document):
    """Find resumable assignments without creating directories or reading arbitrary paths."""
    active = {s["id"] for s in document["stories"] if s["status"] == "in_progress"}
    if not active:
        return []
    return [s["plan"]["id"] for s in assignment_states(repo)
            if "storyScope" in s and s["plan"]["id"] in active]


def _inspect_parts(data, story):
    """Compile ordinary work boundaries using the same grouping rules as Native."""
    from .orchestration import auto_plan

    policy = data["policy"]
    host = data.get("capacity", {})
    parts = story.get("parts", [])
    _need(isinstance(parts, list) and isinstance(host, dict), "Inspect work and available capacity.")
    if any({"behaviorCases", "behaviorAxes", "sizing", "together"}.intersection(item)
           for item in [story, *parts]):
        return None, "Keep all linked cases and model checkpoints with the original writer."
    if (len(parts) < 2 or not policy.get("parallelBenefit") or not policy.get("delegationAllowed")
            or policy["maxWorkers"] < 2 or story.get("resources")
            or not story.get("verification")):
        return None, "Keep coupled work with one writer."
    if (type(host.get("slots")) is not int or host["slots"] < 2
            or host.get("isolatedWorkers") is not True or host.get("independentReview") is not True):
        return None, "Separate workers and independent checks are not confirmed."
    if any("resources" not in part or not part.get("verification") for part in parts):
        return None, "Inspect resources and separate checks before splitting work."
    if any(part["resources"] for part in parts):
        return None, "Keep exclusive resources under one writer."
    outputs = {path for p in parts for path in p["paths"]}
    _need(outputs == set(story["paths"]), "Parts must cover exactly the inspected Story files.")
    reads = {path for p in parts for path in p.get("reads", [])} - outputs
    _need(reads == set(story.get("reads", [])), "Inspect all external inputs on the Story.")
    inspected = [dict(p, outcomeId=story["outcomeId"]) for p in parts]
    plan = auto_plan(data["outcomes"], data["coordinator"], policy, inspected)
    writers = [a for a in plan["activities"] if a["kind"] == "write"]
    if len(writers) != len(parts):
        return None, "The work shares checks, files or a sequential dependency."
    pool = data.get("modelPool")
    if not pool or "workerReserve" not in host or "reviewReserve" not in host:
        return None, "No verified worker and review allowance."
    budget = validate_pool(pool)["budget"]
    price, review = _amount(host["workerReserve"]), _amount(host["reviewReserve"])
    if (not price or not review or "costLimit" not in budget or budget["maxStarts"] < len(parts)
            or len(parts) * (price + review) + review > _amount(budget["costLimit"]["amount"])):
        return None, "Insufficient allowance for the work, independent checks and integration."
    choices = [c["id"] for c in pool["choices"]]
    choice = host.get("choiceId", choices[0] if len(choices) == 1 else None)
    if choice not in choices:
        return None, "Resolve the authorized worker model using normal model routing first."
    # Retry the same approved choice only within BOTH ceilings and the live cost check.
    starts = min(budget["maxStarts"], policy["checkpointAttemptBudget"])
    pool = dict(pool, budget=dict(budget, maxStarts=starts))
    attempts = min(32, starts - len(parts) + 1)
    order = {a["id"]: a["storyIds"][0] for a in writers}
    sources = {p["id"]: p for p in parts}
    children = []
    for writer in writers:
        key = order[writer["id"]]
        part = sources[key]
        children.append(dict(id=key, goal=part["verification"][0], checks=part["verification"],
                             writes=part["paths"], reads=part.get("reads", []),
                             dependsOn=[order[k] for k in writer["dependsOn"]]))
    spec = dict(id=story["id"], storyId=story["id"], modelPool=pool,
                tree=dict(id=story["id"], goal=data["outcomes"][0]["requirement"], children=children),
                profiles={k: dict(depth=1, reserve=host["workerReserve"]) for k in choices},
                maxWorkers=min(host["slots"], policy["maxWorkers"], len(parts)),
                route=[choice] * attempts, reviewReserve=host["reviewReserve"],
                integrationCheck="\n".join(story["verification"]))
    plan_tasks(spec)
    return spec, "Separate checks and independent files can progress together."


def automatic_story(repo, data, *, commit=False, expected=None):
    """Decide before staging. Only activation may create a queue, never launch a worker."""
    from aim_stories import load
    from .story_work import owners
    from .orchestration import auto_plan

    repo = Path(repo).resolve(strict=True)
    authoritative(repo)
    document, token = load(repo, check_evidence=False)
    _need(not commit or (token and token == expected), "Refresh the Story before activation.")
    _need(len(data["stories"]) == 1, "Keep multiple Stories in the Native scheduler.")
    story = data["stories"][0]
    key = _name(story["id"])
    reply = dict(storyId=key, storeSha256=token, authorityGranted=False, committed=False)
    if key in owners(document):
        return dict(reply, mode="native", reason="Resume the existing delivery.")
    card = next((s for s in document["stories"] if s["id"] == key), None)
    _need(card and card["status"] == "in_progress", "Select an existing Story in progress.")
    epic = next(e for e in document["epics"] if e["id"] == card["epicId"])
    _need(epic["status"] == "open" and epic["intentId"] == story["outcomeId"],
          "Use the current Story's actual open Epic and Intent.")
    if key in assignment_stories(repo, document):
        state = _load(repo, repo / ".aim/assignments" / (key + ".json"), key)
        _check_story(repo, state, False)
        reply.update(mode="resume", reason="Keep assignments and spend. Check live permission, capacity "
                     "and budget before claiming more work.")
        if commit:
            reply.update(execute(repo, dict(action="status", id=key)))
        return reply
    _check_story(repo, dict(plan=dict(id=key, storyId=key)), True)
    parent = {k: v for k, v in story.items() if k != "parts"}
    auto_plan(data["outcomes"], data["coordinator"], data["policy"], [parent])
    plan, reason = _inspect_parts(data, story)
    if plan is None:
        # A fallback must respect the same reservations as a queued writer.
        from .graph import _collision, _path_key as checkout_key

        claims = list(_all_claims(repo, document))
        path_key = checkout_key(repo)
        for kind, field in (("read", "reads"), ("write", "paths")):
            conflict = _collision(dict(kind=kind, paths=story.get(field, [])), claims,
                                  path_key, dispatch=True)
            if conflict:
                return dict(reply, mode="wait", reason=conflict)
        return dict(reply, mode="current", reason=reason)
    reply.update(mode="queue", reason=reason)
    if commit:
        reply.update(execute(repo, dict(action="create", id=key, plan=plan), _expected=expected))
        reply["committed"] = True
    return reply


def execute(repo, request, *, _assessment=None, _expected=None):
    """One locked transition per call. A claim is durable before a host receives it."""
    action, key = request["action"], _name(request["id"])
    data = {k: v for k, v in request.items() if k not in ("id", "action")}
    repo = Path(repo).resolve(strict=True)
    authoritative(repo)
    root = repo / ".aim"
    folder = root / "assignments"
    for directory in (root, folder):
        _need(not directory.is_symlink(), "Queue path cannot follow links.")
        directory.mkdir(mode=0o700, exist_ok=True)
    path = folder / (key + ".json")
    with runtime_lock(root / "product-backlog.json", timeout=5):
        if _expected is not None:
            from aim_stories import load

            _need(load(repo, check_evidence=False)[1] == _expected, "Story changed before activation.")
        _need(not path.is_symlink(), "Queue cannot be a symlink.")
        if action == "create":
            _keys(data, ("plan",))
            plan = data["plan"]
            _need(not path.exists(), "Assignments already exist. Resume with status and keep prior spend.")
            _need(plan["id"] == key, "Match the queue ID to the plan.")
            state = dict(plan=plan, profile=digest(plan), attempts=[], reviews=[], overhead={}, peak=0)
        else:
            state = _load(repo, path, key)
        document = None
        if action in ("create", "claim"):
            document = _check_story(repo, state, action == "create")
        elif (root / "product-backlog.json").exists():
            from aim_stories import load

            document, _ = load(repo, check_evidence=False)
        queue = Queue(repo, state)
        queue.occupied = list(_occupied(repo, document or {"deliveries": []}, path))
        assignments = []
        if action == "claim":
            _keys(data, ("slots",))
            assignments = queue.claim(data["slots"])
        elif action in ("status", "history"):
            _keys(data, ())
        elif action != "create":
            if not (_assessment and queue.stale_assessment(action, data, _assessment)):
                queue.event(action, data)
            queue.refresh()
        result = queue.status()
        if action == "history":
            result.update(attempts=state["attempts"], reviews=state["reviews"], overhead=state["overhead"])
        if action not in ("status", "history"):
            _write(path, state)
        return dict(result, assignments=assignments)


def drive(repo, queue_id, *, slots, worker, review):
    """Trusted host adapter. Each worker receives only its assignment.

    worker returns a submit or confirmed stop event. review runs outside the worker
    and returns a verify/reject or integrate/rework event. A missing host response
    must never be treated as a confirmed stop. No callbacks come from plan data.
    """
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

    def send(action, **data):
        return execute(repo, dict(id=queue_id, action=action, **data))

    def consume(item, result, allowed):
        _need(
            isinstance(result, dict)
            and result.get("action") in allowed
            and not {"id", "ticket"}.intersection(result),
            "Unexpected host response.",
        )
        request = dict(id=queue_id, ticket=item["ticket"], **result)
        return execute(repo, request, _assessment=item.get("snapshot"))

    _need(type(slots) is int and 1 <= slots <= 128, "Invalid host capacity.")
    send("status")  # Validate the queue path before locking the driver.
    active = {}
    unconfirmed = []
    # Serialize automatic drivers. Queue operations still take the separate Story lock.
    with (
        runtime_lock(Path(repo) / ".aim/assignments/driver"),
        ThreadPoolExecutor(max_workers=slots) as pool,
    ):
        current = send("status")
        review_paused = False
        while True:
            if not review_paused and not current["budgetHold"] and (current["pending"] or current["integration"]):
                item = current["pending"][0] if current["pending"] else current["integration"]
                allowed = ("verify", "reject") if current["pending"] else ("integrate", "rework")
                try:
                    verdict = review(item)
                except (OSError, TimeoutError):
                    # Drain already dispatched workers, leave the review pending.
                    unconfirmed.append(item["ticket"])
                    review_paused = True
                else:
                    current = consume(item, verdict, allowed)
                    continue
            free = 0 if review_paused else slots - len(current["running"])
            if "ready" in current["states"].values() and free > 0:
                current = send("claim", slots=free)
                for job in current["assignments"]:
                    active[pool.submit(worker, job)] = job
            if not active:
                return dict(current, unconfirmed=unconfirmed)
            completed, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in completed:
                job = active.pop(future)
                try:
                    result = future.result()
                except (OSError, TimeoutError):
                    # Host transport failure does not confirm the worker has stopped.
                    unconfirmed.append(job["ticket"])
                    continue
                current = consume(job, result, ("submit", "stop"))
