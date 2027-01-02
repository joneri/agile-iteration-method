#!/usr/bin/env python3
# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_route.py
"""Select a delivery route for new implementation work, without changing project state."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import stat
import sys


# Legacy state can live in the root or in a registered or detached workspace.
LEGACY_MARKERS = {
    "state.json", "epic.md", "ui-portfolio.json", "portfolio-run.json", "portfolio-backlog.json",
    "portfolio-control.json", "portfolio", "workspaces",
}


def existing_records(repo):
    directory = repo / ".aim"
    try:
        mode = directory.lstat().st_mode
    except FileNotFoundError:
        return set()
    if not stat.S_ISDIR(mode):
        raise ValueError(".aim must be a local directory.")
    return {entry.name for entry in directory.iterdir()}


def unfinished(document):
    from aim_quality.deferral import execution_active
    for delivery in document["deliveries"]:
        if execution_active(document, delivery):
            return delivery["id"]
    for delivery in document["deliveries"]:
        if delivery["status"] not in {"accepted", "cancelled", "completed"}:
            return delivery["id"]
    for story in document["stories"]:
        if story["status"] != "done":
            return story["id"]
    for epic in document["epics"]:
        if epic["status"] == "open":
            return epic["id"]
    framed = {epic["intentId"] for epic in document["epics"]}
    return next((intent["id"] for intent in document["intents"] if intent["id"] not in framed), None)


def observation_route(repo, document):
    from aim_observations import project
    view = project(repo, document)
    if view["issues"] or not view["entries"]:
        raise ValueError("Cannot resolve observation history: " + " ".join(view["issues"]))
    # The current graph is a display choice. Prior owner decisions can stay open.
    for entry in sorted(view["entries"], key=lambda item: item["id"] != view["currentId"]):
        for story in entry["stories"]:
            if story["column"] == "done" and not story["sourceStale"]:
                continue
            return dict(route="observation", reason="Outstanding exception delivery",
                        item=entry["graph"]["deliveryId"], story=story["id"],
                        next="Inspect aim_observations.py status and the recorded decision boundary. "
                             "Use decision-context for an actual owner decision.")


def legacy_workspaces(aim, records):
    from aim_start import _catalog
    from aim_legacy_cleanup import WORKSPACE_FILES, WORKSPACE_DIRS
    markers = WORKSPACE_FILES | WORKSPACE_DIRS
    paths = set()
    if "ui-portfolio.json" in records:
        _, _, declared = _catalog(aim)
        paths.update(path for _, path in declared)
    if records.intersection({"state.json", "epic.md"}):
        paths.add(aim)
    for name in records.intersection({"portfolio", "workspaces"}):
        parent = aim / name
        if parent.is_symlink() or not parent.is_dir():
            raise ValueError(f"Invalid legacy workspace container: {parent}")
        for child in parent.iterdir():
            if child.is_symlink():
                raise ValueError(f"Linked legacy workspace: {child}")
            if child.is_dir() and any(item.name in markers for item in child.iterdir()):
                paths.add(child)
    return sorted(paths)


def legacy_item(repo, records):
    from aim_backlog import _load_existing
    from aim_portfolio import load_portfolio_control
    from aim_portfolio_run import load_run
    from aim_runtime_contract import _runtime_state_schema, _schema_issues
    from aim_start import _allocated_increment_ids, _read_state, _validate_declared_state

    aim = repo / ".aim"
    if "portfolio-run.json" in records:
        run = load_run(repo)
        if run["status"] in {"running", "paused"}:
            return run["runId"]
    if "portfolio-control.json" in records:
        control = load_portfolio_control(aim)
        if not control["configured"] or not control["valid"]:
            raise ValueError(control["issue"] or "Invalid portfolio control file.")

    closed = {}
    workspaces = legacy_workspaces(aim, records)
    schema = _runtime_state_schema(repo) if workspaces else None
    for workspace in workspaces:
        state = _read_state(workspace)
        if state is None:
            raise ValueError(f"Legacy workspace lacks its checkpoint: {workspace}")
        if state.get("epicStatus") != "epic_complete":
            return (workspace / "state.json").relative_to(repo).as_posix()
        _validate_declared_state(str(workspace), state)
        issues = _schema_issues(state, schema)
        if issues or state["activeIncrementId"] is not None or state["lastGatePassed"] != "Gate E":
            raise ValueError(f"Inconsistent closed legacy checkpoint: {workspace}")
        closed[state["epicId"]] = _allocated_increment_ids(workspace, state)

    if "portfolio-backlog.json" in records:
        for item in _load_existing(aim / "portfolio-backlog.json")["items"]:
            if item.get("runtimeIncrementId") not in closed.get(item["epicId"], ()):
                return item["id"]
    return None


def select(repo, managed=False):
    repo = Path(repo).resolve(strict=True)
    if not repo.is_dir():
        raise ValueError("Select the project root directory.")
    from aim_quality.files import authoritative
    authoritative(repo)
    records = existing_records(repo)
    if records.intersection({"product-backlog.json", "delivery-observations.json"}):
        from aim_stories import load
        document, digest = load(repo, check_evidence=False)
        if digest is None and "product-backlog.json" in records:
            raise ValueError("Product backlog disappeared during routing. Retry from the project root.")
        current = unfinished(document)
        if current:
            from aim_quality.deferral import active_deliveries, delivery_choices
            active = active_deliveries(document)
            route = dict(route="native", reason="Existing product work", item=current,
                         next="Match the request to its deliveryId or plan an independent Story alongside existing work.")
            from aim_quality.story_work import waiting, owners
            work = [s for s in document['stories'] if 'work' in s and s['status'] != 'done']
            pending = [d for d in document["deliveries"] if d["status"] == "acceptance"
                       and any(waiting(s) and s['id'] in {i['id'] for i in d['stories']} for s in document['stories'])]
            if work:
                route.update(storyIds=[s['id'] for s in work],
                    next="Read aim_stories.py --repo . board and resume the named Story. Use move or finish without replanning.")
                if not active:
                    route['item'] = next((s['id'] for s in work if s['status'] != 'ready'), work[0]['id'])
            from aim_quality.task_queue import assignment_stories
            planned = owners(document)
            standalone = [s["id"] for s in work if s["status"] == "in_progress" and s["id"] not in planned]
            if standalone:
                route["standaloneStories"] = standalone
            assigned = assignment_stories(repo, document)
            if assigned:
                route["assignmentStories"] = assigned
                route["next"] = ("Match the requested Story. For an existing assignment use tasks status "
                                 "before resuming. Preserve running tickets, reviewed work and cost.")
            if pending:
                route["pendingOwnerDeliveryIds"] = [d["id"] for d in pending]
            if len(active) > 1 or (not active and len(pending) > 1):
                route.update(item=None, activeDeliveries=delivery_choices(active))
            return route
        if "delivery-observations.json" in records:
            observed = observation_route(repo, document)
            if observed:
                return observed
    if records.intersection(LEGACY_MARKERS):
        legacy = legacy_item(repo, records)
        if legacy:
            return dict(route="legacy", reason="Existing legacy work", item=legacy,
                        next="Resolve the requested outcome against the legacy checkpoint before editing.")
    if managed:
        return dict(route="native", reason="Managed delivery requested",
                    next="Bind the original request and obtain the approved delivery receipt before product edits.")
    return dict(route="direct", reason="No outstanding managed work found",
                next="Read references/direct-delivery.md. For consequential behavior, start in the "
                     "project test file. Reuse coverage or save the first real flow. Give versions "
                     "distinct values. After saving, check saved and protected values with a separate "
                     "fresh reader before any further write. Keep the original view open. Leave the "
                     "editor normally and act before reload or reselection. Check the revision "
                     "used and the actual effect. "
                     "Format source as you write. Run the test and report path, command and result. "
                     "For presentation alone, inspect the change in use.",
                followUp="Replace an input or result during use where relevant. Resume before "
                         "refreshing, then verify recovery. For a serious silent risk, show "
                         "the intended assertion catches the old bug or an isolated fault.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path, help="Target project root")
    parser.add_argument("--plan-input", type=Path, help="Inspected Story boundaries and actual execution policy")
    parser.add_argument("--routing", type=Path, help="Inspected task and observed model options for planning")
    parser.add_argument("--sizing-input", type=Path, help="Local checkpoint comparison for one assignment")
    parser.add_argument("--model", help="Actual writer model for local work packages")
    parser.add_argument("--reasoning-effort", help="Actual writer effort, when known")
    parser.add_argument("--managed", action="store_true", help="Request a managed plan for new work")
    parser.add_argument("--file", action="append", default=[], help="Known project-relative path, repeatable")
    parser.add_argument("--text", default="", help="Short sanitized technical risk for optional local recall")
    args = parser.parse_args()
    try:
        result = select(args.repo, args.managed)
        if result["route"] in ("direct", "native"):
            spec = json.loads(args.sizing_input.read_text()) if args.sizing_input else None
            if spec is not None:
                from aim_quality.sizing import sizing
                result["sizingAdvice"] = sizing(spec)
            inputs = json.loads(args.plan_input.read_text()) if args.plan_input else None
            if inputs is not None and any('parts' in s or s['id'] in result.get('standaloneStories', [])
                                          for s in inputs['stories']):
                from aim_quality.task_queue import automatic_story
                result['execution'] = automatic_story(args.repo, inputs)
                result['next'] = {
                    'queue': 'Run aim_orchestrate.py activate with this same input and current store digest. Then use tasks under model-pools.md.',
                    'resume': 'Use tasks status. Preserve tickets and spend. Recheck live authority and capacity before claiming.',
                    'wait': 'Wait for the conflicting reservation. Recheck the files before starting.',
                    'native': 'Resume the existing approved delivery.',
                    'current': 'Keep one writer. Preserve review, isolation, budget and owner decisions.'
                }[result['execution']['mode']]
            elif args.plan_input:
                from aim_quality.orchestration import auto_plan
                if spec is not None and len(inputs["stories"]) == 1 and spec['role']=='development':
                    from aim_quality.behavior import cases
                    story = inputs["stories"][0]
                    if cases(story) == cases(spec) and story.get('together',[]) == spec.get('together',[]):
                        story.setdefault('sizing', spec)
                plan = auto_plan(inputs["outcomes"], inputs["coordinator"], inputs["policy"], inputs["stories"])
                if sum(task['kind'] == 'write' for task in plan['activities']) > 1:
                    if result["route"] == "direct":
                        result = select(args.repo, managed=True)
                        result["reason"] = "Independent Stories can progress together."
                    result["executionPlan"] = plan
                elif result["route"] == "native":
                    result["executionPlan"] = plan
                if args.model and result["route"] == "direct":
                    from aim_quality.sizing import work_packages
                    pair = dict(model=args.model, reasoningEffort=args.reasoning_effort)
                    layout = work_packages(plan['orchestration']['nodes'][0],pair)
                    if layout:
                        result['workPackages'] = layout
            elif spec is not None and spec['role']=='development' and result["route"]=="direct":
                from aim_quality.behavior import cases
                from aim_quality.sizing import matched_layout, work_packages
                pair = (dict(model=args.model, reasoningEffort=args.reasoning_effort)
                        if args.model else spec)
                node = dict(behaviorCases=cases(spec),together=spec.get('together',[]))
                node['sizing'] = matched_layout(spec,node['behaviorCases'],node['together'])
                layout = work_packages(node,pair)
                if layout:
                    result['workPackages'] = layout
            if args.routing:
                from aim_quality.routing import choose
                policy = json.loads(args.routing.read_text())
                if args.model and 'only' in policy:
                    policy['current'] = dict(model=args.model, reasoningEffort=args.reasoning_effort)
                result['modelAdvice'] = choose(policy)
            result["coordination"] = (
                "Inspect live tools and permissions yourself. Never ask the owner to pick an agent type. "
                "Stay in this session for small work. For useful overlap or separation, apply "
                "native-orchestration.md#choose-how-to-run-the-work. Activation checks local Codex automatically. Supply --host facts on "
                "bound pulse and recheck at dispatch. Unknown support is unavailable. "
                "Use one coordinator. When delegated, choose role coordination before activation. After handoff, relay only. For a shared budget use --usage with allocation, including setup and review. "
                "Respect exact owner settings. For approved pools use --routing per model-pools.md. "
                "Group shared behavior. Name separate verification cases, shared writes and dependencies. "
                "Give Luna short sequential workPackages using the same writer. Keep coupled cases together. "
                "For model-specific checkpoints use --sizing-input per model-pools.md. Keep the same writer. "
                "For separable work under one unplanned Story include inspected parts and capacity in --plan-input per model-pools.md. Follow execution and next. "
                "For useful overlap, supply --plan-input before editing. Preserve existing plans. "
                "For Native use stage, then after approval use aim_orchestrate.py pulse --slots (schedule --slots) "
                "with free capacity. Launch authorized ready workers concurrently. Wait for events, refill on results. "
                "Prefer notifications or the longest interruptible host wait within budget. "
                "Use behaviorAxes or behaviorCases for interacting modes. Reproduce material findings before "
                "editing and compare probe results after. Check write scope against the actual checkout.")
            if "item" not in result:
                from aim_quality.focus import delivery_advice
                result["advice"] = delivery_advice(args.repo.resolve(), args.file, args.text,
                                                   direct=result["route"] == "direct")
            result["engineering"] = (
                "Use applicable checks and verify any untrusted hints against the project. "
                "For a newly identified risk or area, use the installed aim_engineering.py --repo . focus "
                "with --file <relative-path> or --text <sanitized-risk>. Use a relevant check "
                "in the product. Skip repeated lookups and routine role announcements."
            )
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
