#!/usr/bin/env python3
# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_orchestrate.py
"""Native graph planning and ledger-backed orchestration. Never launches agents."""
import argparse
import json
import signal
import sys
from pathlib import Path

from aim_quality.orchestration import construct_default_graph, validate_graph, assess_campaign
from aim_quality.orchestration_runtime import prepare_plan, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("handoff", "resume", "stage", "compare", "choose", "sizing", "tasks", "usage", "event", "pulse", "probe", "coverage",
                        "scope", "schedule", "prepare", "integrate", "cleanup", "workspaces", "default",
                        "validate", "assess", "plan", "status", "checkpoint", "activate", "observe", "decide"))
    parser.add_argument("--input", type=Path, help="JSON file; stdin when omitted")
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--expected-sha256")
    parser.add_argument("--outcome")
    parser.add_argument("--session", help="Actual host session for single-coordinator scheduling")
    parser.add_argument("--routing", type=Path, help="Task contexts and host pairs for the selected Native delivery")
    parser.add_argument("--usage", type=Path, help="Optional rate card and counters for pulse")
    parser.add_argument("--codex-turn", nargs=4, action="append", default=[],
                        metavar=("ROLE", "SESSION", "TURN", "JSONL"), help="Explicit host export for usage or pulse")
    parser.add_argument("--resume-from", help="Fresh-context handoff digest, for handoff or pulse")
    parser.add_argument("--since", help="Previous pulse cursor")
    parser.add_argument("--wait-seconds", type=float, help="Block on a previously observed idle pulse")
    parser.add_argument("--slots", type=int, help="Currently available, authorized worker slots")
    parser.add_argument("--host", help="Live per-activity capability observations as inline JSON for one delivery")
    parser.add_argument("--delivery-id", action="append", help="Select delivery, repeatable")
    parser.add_argument("--confirm-probe-stopped", metavar="ID", help="Host confirms this integrated check stopped")
    parser.add_argument("--sandbox-launcher", help="Absolute path to a trusted host check wrapper")
    parser.add_argument("--require-sandbox", action="store_true", help="Refuse a check without a host wrapper")
    parser.add_argument("--check", nargs=argparse.REMAINDER, help="Explicit trusted probe or integration command")
    args = parser.parse_args()
    try:
        if args.confirm_probe_stopped is not None and args.operation != 'integrate':
            raise ValueError('Only integrate can reconcile a pending check.')
        if args.check and args.operation in ('probe', 'integrate'):
            signal.signal(signal.SIGTERM, signal.default_int_handler)
        if args.require_sandbox or args.sandbox_launcher is not None:
            from aim_quality.execution import host_command
            if args.operation not in ('probe', 'integrate') or args.repo is None:
                raise ValueError('Use sandbox options with probe or integrate and --repo.')
            args.check = host_command(args.repo, args.check, args.sandbox_launcher, args.require_sandbox)
        if args.session is not None and args.operation not in ('pulse','schedule','event','resume'):
            raise ValueError('Use --session with pulse, schedule, event or resume.')
        if args.routing and args.operation not in ('pulse','schedule'):
            raise ValueError('Use --routing with pulse or schedule.')
        if args.routing and (args.input or not args.session or len(args.delivery_id or [])!=1):
            raise ValueError('Automatic routing needs one delivery and the calling session, without manual selections.')
        options = dict(caller=args.session, routing=json.loads(args.routing.read_text()) if args.routing else None)
        if args.host is not None:
            if (args.operation not in ('pulse', 'schedule') or not args.session
                    or len(args.delivery_id or []) != 1 or args.wait_seconds is not None):
                raise ValueError('Use live --host observations on one pulse or schedule with --session and one delivery.')
            options['host'] = json.loads(args.host)
            if not isinstance(options['host'], dict):
                raise ValueError('Map activity IDs to current host observations.')
        def meter(deliveries, scoped=True):
            from aim_quality.usage import summarize
            raw = json.loads(args.usage.read_text())
            if not scoped and 'allocation' not in raw:
                deliveries = [d for d in deliveries if 'ownership' in d.get('orchestrationActivation',{})]
            return summarize(raw, args.codex_turn, deliveries=deliveries, repo=args.repo)

        if args.codex_turn and not args.usage and args.operation!='usage':
            raise ValueError('Supply --usage to price scoped turns.')
        if args.usage and args.operation not in ('choose','pulse','event'):
            raise ValueError('Use --usage with choose, pulse or a start event.')
        if args.operation in ("choose","compare"):
            from aim_quality.routing import choose, compare
            action = choose if args.operation=="choose" else compare
            data = json.loads(args.input.read_text() if args.input else sys.stdin.read())
            print(json.dumps(action(data, meter=meter([])) if args.usage else action(data)))
            return 0
        if args.resume_from is not None and args.operation not in ('handoff', 'pulse'):
            raise ValueError('Use handoff or pulse to read a handoff.')
        if args.wait_seconds is not None and args.operation != 'pulse':
            raise ValueError('Only pulse can wait for a change.')
        if args.operation == "tasks":
            from aim_quality.task_queue import execute as task_event, plan_tasks
            data = json.loads(args.input.read_text() if args.input else sys.stdin.read())
            if not isinstance(data, dict):
                raise ValueError('Supply a task request.')
            if data.get('action') == 'simulate':
                from aim_quality.task_simulation import simulate
                result = simulate(**{k:v for k,v in data.items() if k!='action'})
            elif data.get('action') == 'preview':
                result = dict(tasks=plan_tasks(data['plan']), authorityGranted=False)
            elif args.repo is not None:
                result = task_event(args.repo, data)
            else:
                raise ValueError('Supply --repo for assignment queue operations.')
            print(json.dumps(result, ensure_ascii=False))
            return 0
        if args.operation == "usage":
            from aim_quality.usage import summarize
            data = json.loads(args.input.read_text() if args.input else sys.stdin.read())
            deliveries = []
            if args.delivery_id:
                from aim_stories import load, _by_id
                if not args.repo:
                    raise ValueError('Supply --repo with a delivery meter.')
                document, _ = load(args.repo.resolve(), check_evidence=False)
                deliveries = [_by_id(document,'deliveries',key) for key in args.delivery_id]
            print(json.dumps(summarize(data, args.codex_turn, deliveries=deliveries, repo=args.repo)))
            return 0
        if args.operation == "resume":
            from aim_quality.orchestration_runtime import resume
            if not args.repo or len(args.delivery_id or []) != 1 or args.input or not args.expected_sha256:
                raise ValueError('Use resume with --repo, one --delivery-id, --session and --expected-sha256.')
            print(json.dumps(resume(args.repo.resolve(), args.delivery_id[0], args.session, args.expected_sha256)))
            return 0
        if args.operation == "handoff":
            from aim_quality.coordination import handoff
            if not args.repo or not args.repo.is_dir():
                raise ValueError('Select the project with --repo.')
            source = None
            if args.input or not (args.delivery_id or args.resume_from):
                source = json.loads(args.input.read_text() if args.input else sys.stdin.read())
            print(json.dumps(handoff(args.repo.resolve(), args.delivery_id, source, args.resume_from)))
            return 0
        if args.operation == "sizing":
            from aim_quality.sizing import sizing
            data = json.loads(args.input.read_text() if args.input else sys.stdin.read())
            print(json.dumps(sizing(data), ensure_ascii=False))
            return 0
        if args.operation in ('probe', 'coverage', 'scope'):
            from aim_quality.behavior import coverage, probe
            from aim_quality.write_scope import direct
            if args.repo is None or not args.repo.is_dir():
                raise ValueError('Select the project with --repo.')
            operation = {'probe': probe, 'coverage': coverage, 'scope': direct}[args.operation]
            data = json.loads(args.input.read_text() if args.input else sys.stdin.read())
            options = dict(command=args.check) if args.operation == 'probe' else {}
            print(json.dumps(operation(args.repo.resolve(), data, **options)))
            return 0
        if args.operation in {"stage", "event", "pulse", "schedule", "prepare", "integrate", "cleanup", "workspaces"}:
            if args.repo is None:
                raise ValueError("--repo is required for ledger operations.")
            if args.operation in {"stage", "event"}:
                from aim_quality.coordination import event_result, stage_result
                apply = stage_result if args.operation == "stage" else event_result
                data = json.loads(args.input.read_text() if args.input else sys.stdin.read())
                if args.operation=='event':
                    from aim_quality.scheduling import host_caller
                    actual = host_caller(args.session, data['coordinatorSession'])
                    if actual is not None and actual!=data['coordinatorSession']:
                        raise ValueError('Only the active coordinator records worker events.')
                if args.usage and data['event']!='start':
                    raise ValueError('Only start events consume a new allocation.')
                result = apply(args.repo, data, args.expected_sha256, **({'meter':meter} if args.usage else {}))
            elif args.operation == "pulse":
                from aim_quality.coordination import pulse, wait_for_change
                selections = json.loads(args.input.read_text()) if args.input else None

                def project():
                    return pulse(args.repo, slots=args.slots, delivery_ids=args.delivery_id,
                                 selections=selections, since=args.since, cost=meter if args.usage else None, resume=args.resume_from, **options)

                watch = ([args.usage] if args.usage else []) + [Path(t[3]) for t in args.codex_turn]
                result = project() if args.wait_seconds is None else wait_for_change(
                    args.repo, args.since, args.wait_seconds, project, watch)
            elif args.operation == "schedule":
                from aim_quality.scheduling import schedule
                result = schedule(args.repo, slots=args.slots, delivery_ids=args.delivery_id,
                                  selections=json.loads(args.input.read_text()) if args.input else None, **options)
            else:
                from aim_quality.workspaces import operate
                request = {} if args.operation == "workspaces" else json.loads(
                    args.input.read_text() if args.input else sys.stdin.read())
                result = operate(args.repo, args.operation, request, args.expected_sha256, args.check,
                                 stopped_probe=args.confirm_probe_stopped)
            print(json.dumps(result, ensure_ascii=False, indent=None if args.operation in ("event","pulse") else 2))
            return 0
        if args.operation in {"status", "checkpoint"}:
            from aim_stories import load
            if args.repo is None:
                raise ValueError("--repo is required for ledger operations.")
            document, store_hash = load(args.repo)
            if args.operation == 'checkpoint':
                from aim_quality.orchestration_runtime import campaign_for, latest_observation
                campaign = campaign_for(document, args.outcome)
                if campaign is None:
                    raise ValueError('Choose an existing original --outcome.')
                record = latest_observation(campaign, checkpoint=True)
                if record is None:
                    raise ValueError('No usable source checkpoint was recorded.')
                checkpoint = record['sourceCheckpoint']
                if checkpoint['kind'] == 'git':
                    from aim_stories import _orchestration_checkpoint
                    _orchestration_checkpoint(args.repo, record['sourceBindings'], checkpoint['commit'])
                result = dict(outcomeId=args.outcome, sourceCheckpoint=checkpoint)
            else:
                result = dict(storeSha256=store_hash, **summary(document))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        data = json.loads(args.input.read_text() if args.input else sys.stdin.read())
        if args.operation == "activate" and "stories" in data:
            from aim_quality.task_queue import automatic_story
            if not args.repo or not args.expected_sha256:
                raise ValueError('Supply --repo and the inspected Story digest.')
            result = automatic_story(args.repo, data, commit=True, expected=args.expected_sha256)
        elif args.operation == "default":
            result = construct_default_graph(data["pattern"], data["outcomes"], data["coordinator"], data["policy"])
        elif args.operation == "validate":
            result = validate_graph(data)
        elif args.operation == "assess":
            result = assess_campaign(data)
        elif args.operation == "plan":
            if "graph" in data:
                result = prepare_plan(data["graph"], data["storyOutcomes"])
            else:
                from aim_quality.orchestration import auto_plan
                result = auto_plan(data["outcomes"], data["coordinator"], data["policy"], data["stories"])
        else:
            from aim_stories import execute, compact_result
            if args.repo is None:
                raise ValueError("--repo is required for ledger operations.")
            data["action"] = args.operation
            result = compact_result(execute(args.repo, "orchestrate", data, args.expected_sha256), receipt=True)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except KeyboardInterrupt:
        print(json.dumps({"error": "Operation cancelled. Inspect pending work.", "authorityGranted": False}),
              file=sys.stderr)
        return 130
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(json.dumps({"error": str(exc), "authorityGranted": False, **getattr(exc, "details", {})}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
