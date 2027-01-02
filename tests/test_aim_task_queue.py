"""Exercise independent assignments with local workers, never paid model calls."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aim_quality.task_queue import execute, plan_tasks
from aim_quality.task_simulation import fixture, simulate


class TaskQueue(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.plan = fixture(4)
        self.q = self.plan["id"]

    def call(self, action, **kw):
        return execute(self.repo, dict(action=action, id=self.q, **kw))

    def start(self):
        self.call("create", plan=self.plan)
        return self.call("claim", slots=4)["assignments"]

    def submit(self, job, session="dev", cost=1):
        for path in job["writes"]:
            dest = self.repo / path
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_text("new candidate " + job["ticket"])
        return self.call("submit", ticket=job["ticket"], session=session, choice=job["choice"], cost=cost)[
            "pending"
        ][0]

    def proof(self, pending, **overrides):
        body = dict(
            ticket=pending["ticket"],
            snapshot=pending["snapshot"],
            reviewer="tester",
            checks={
                key: dict(passed=True, observation="Compared the submitted sample.")
                for key in pending["checks"]
            },
        )
        body.update(overrides)
        path = "proof-" + pending["ticket"] + ".json"
        (self.repo / path).write_text(json.dumps(body))
        return path

    def test_early_exit_and_recovery(self):
        a, b = self.start()
        self.assertNotIn(b["id"], str(a["checks"]))
        self.assertFalse(self.call("claim", slots=4)["assignments"])
        self.assertEqual(len(self.call("status")["running"]), 2)
        result = self.call("stop", ticket=a["ticket"], reason="early exit", cost=1, session="lost")
        self.assertEqual(result["verified"], 0)
        (retry,) = self.call("claim", slots=4)["assignments"]
        self.assertNotEqual(retry["ticket"], a["ticket"])
        with self.assertRaises(ValueError):
            self.call("stop", ticket=a["ticket"], reason="late", cost=1, session="lost")
        self.assertEqual(self.call("status")["starts"], 3)

    def test_independent_evidence_and_current_files(self):
        a, b = self.start()
        item = self.submit(a)
        self.assertEqual(self.call("status")["verified"], 0)
        for change in (
            dict(checks={}),
            dict(reviewer="dev"),
            dict(snapshot="wrong"),
            dict(checks=dict.fromkeys(item["checks"], False)),
        ):
            with self.assertRaises(ValueError):
                self.call("verify", ticket=a["ticket"], proof=self.proof(item, **change), cost=0)
        path = self.proof(item)
        state = self.call("verify", ticket=a["ticket"], proof=path, cost=0)
        self.assertEqual(state["verified"], 1)
        self.assertEqual(len(self.call("claim", slots=1)["assignments"]), 1)
        (self.repo / a["writes"][0]).write_text("changed")
        status = self.call("status")
        self.assertEqual(status["verified"], 0)
        self.assertFalse(status["integrated"])

    def test_block_resume_escalation_and_budget(self):
        self.plan["modelPool"]["budget"]["maxStarts"] = 3
        a, b = self.start()
        self.call("stop", ticket=a["ticket"], reason="waiting", cost=1, session="first", blocked=True)
        self.assertFalse(self.call("claim", slots=1)["assignments"])
        self.call("unblock", task=a["id"], ticket=a["ticket"])
        (retry,) = self.call("claim", slots=1)["assignments"]
        self.call("stop", ticket=retry["ticket"], reason="failed", cost=1, session="second")
        self.assertEqual(self.call("status")["cost"], "2")
        self.assertFalse(self.call("claim", slots=1)["assignments"])

    def test_actual_spend_leaves_insufficient_review_reserve(self):
        from aim_quality.task_queue import drive

        self.plan["modelPool"]["budget"]["costLimit"]["amount"] = 4
        self.call("create", plan=self.plan)

        def worker(job):
            (self.repo / job["writes"][0]).write_text("result")
            return dict(action="submit", choice=job["choice"], session=job["ticket"], cost=3)

        result = drive(self.repo, self.q, slots=1, worker=worker, review=self.fail)
        self.assertFalse(result["overBudget"])
        self.assertTrue(result["budgetHold"])
        self.assertEqual(len(result["pending"]), 1)
        self.assertEqual(result["starts"], 1)

    def test_simulated_agents_including_integrated_rejection(self):
        for count in (4, 24, 96):
            result = simulate(count, faults=True)
            self.assertEqual(result["verified"], count)
            self.assertTrue(result["integrated"])
            self.assertGreater(result["starts"], count)
            self.assertGreater(result["escalations"], 0)
            self.assertGreater(result["integrationFailures"], 0)
            self.assertLessEqual(result["peak"], 4)
            self.assertGreater(result["peak"], 1)
            self.assertEqual(result["sessions"], result["starts"])
            self.assertFalse(result["authorityGranted"])

    def test_hierarchical_planning(self):
        spec = fixture(96)
        for choice, count in [("whole", 1), ("area", 6), ("part", 24), ("unit", 96)]:
            spec["route"] = [choice]
            planned = plan_tasks(spec)
            self.assertEqual(len(planned), count)
            self.assertEqual(sum(len(t["checks"]) for t in planned), 96)

    def test_portable_cli(self):
        for folder in [ROOT, ROOT / "skills/agile-iteration-method"]:
            r = subprocess.run(
                [sys.executable, str(folder / "scripts/aim_orchestrate.py"), "tasks"],
                input=json.dumps(dict(action="simulate", size=4, faults=True)),
                capture_output=True,
                text=True,
                cwd=self.repo,
                timeout=30,
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(json.loads(r.stdout)["integrated"])
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_conflicts_cycles_and_paths_are_rejected(self):
        from copy import deepcopy

        for field, value in [
            ("writes", ["out-2.txt"]),
            ("writes", [".aim/status"]),
            ("reads", ["../external"]),
            ("dependsOn", ["t4"]),
            ("dependsOn", ["absent"]),
            ("checks", []),
        ]:
            bad = deepcopy(self.plan)
            bad["tree"]["children"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                plan_tasks(bad)
        self.plan["route"] = ["unapproved"]
        with self.assertRaises(ValueError):
            plan_tasks(self.plan)

    def test_missing_proof_failure_and_escalation_leave_unrelated_work_free(self):
        a, b = self.start()
        for action, kw in [("submit", dict(choice=a["choice"])), ("stop", dict(reason="no result"))]:
            result = self.call(action, ticket=a["ticket"], session="session-" + action, cost=1, **kw)
            self.assertFalse(result["pending"])
            (a,) = self.call("claim", slots=4)["assignments"]
        self.assertEqual(a["choice"]["id"], "whole")
        state = self.call("stop", ticket=a["ticket"], session="last", cost=1, reason="cannot complete")
        self.assertEqual(state["states"][a["id"]], "escalate")
        item = self.submit(b)
        state = self.call("verify", ticket=b["ticket"], proof=self.proof(item), cost=1)
        self.assertEqual(state["verified"], 1)
        self.assertEqual(state["starts"], 4)
        self.assertEqual(state["cost"], "5")

    def test_reject_wrong_model_and_prevent_reused_session_and_double_cost(self):
        a, b = self.start()
        state = self.call(
            "submit", ticket=a["ticket"], session="abc", choice=b["choice"] | {"model": "other"}, cost=1
        )
        self.assertEqual(state["verified"], 0)
        self.assertEqual(state["pending"], [])
        with self.assertRaises(ValueError):
            self.submit(b, session="abc")
        self.assertEqual(self.call("status")["cost"], "1")

    def test_concurrent_claims_and_budget(self):
        from concurrent.futures import ThreadPoolExecutor

        self.plan["modelPool"]["budget"]["costLimit"]["amount"] = 4
        self.call("create", plan=self.plan)
        with ThreadPoolExecutor(max_workers=4) as pool:
            wins = list(pool.map(lambda _: self.call("claim", slots=4)["assignments"], range(4)))
        (a,) = [j for jobs in wins for j in jobs]
        self.assertEqual(self.call("status")["reserved"], "4")
        self.assertEqual(self.call("status")["starts"], 1)
        end = self.call("stop", ticket=a["ticket"], session="lost", reason="timeout", cost=5)
        self.assertTrue(end["overBudget"])
        self.assertFalse(self.call("claim", slots=1)["assignments"])

    def test_source_and_proof_invalidation_after_integration(self):
        from aim_quality.task_queue import drive

        def work(job):
            (self.repo / job["writes"][0]).write_text(job["ticket"])
            return dict(action="submit", choice=job["choice"], session=job["ticket"], cost=1)

        def review(item):
            return dict(action="verify" if "id" in item else "integrate", proof=self.proof(item), cost=0)

        self.call("create", plan=self.plan)
        completed = drive(self.repo, self.q, slots=2, worker=work, review=review)
        self.assertTrue(completed["integrated"])
        self.assertEqual(completed["starts"], 4)
        self.assertEqual(self.call("claim", slots=4)["assignments"], [])
        old = self.call("history")["attempts"]
        (self.repo / next(iter(old[0]["proof"]))).write_text("edited")
        status = self.call("status")
        self.assertFalse(status["integrated"])
        self.assertEqual(status["verified"], 1)
        done = drive(self.repo, self.q, slots=2, worker=work, review=review)
        self.assertTrue(done["integrated"])
        self.assertEqual(done["starts"], 7)

    def test_story_cannot_finish_on_unverified_task_or_schedule_while_paused(self):
        from aim_stories import execute as stories

        ac = [dict(id="AC-1", text="All samples correct.")]
        self.q = self.plan["id"] = self.plan["storyId"]
        catalog = dict(
            intents=[dict(id="INT-A", statement="Measured assignments")],
            epics=[
                dict(
                    id="EPIC-A",
                    title="Samples",
                    intentId="INT-A",
                    outcome="All cases",
                    acceptanceCriteria=ac,
                )
            ],
            stories=[
                dict(
                    id=self.q,
                    epicId="EPIC-A",
                    title="A sample",
                    status="ready",
                    persona="Owner",
                    need="independent proofs",
                    benefit="trust",
                    priority=1,
                    acceptanceCriteria=ac,
                )
            ],
        )
        r = stories(self.repo, "import", catalog, None)

        def move(column, r):
            return stories(self.repo, "move", dict(storyIds=[self.q], column=column), r["storeSha256"])

        r = move("in_progress", r)
        self.call("create", plan=self.plan)
        with self.assertRaisesRegex(ValueError, "integration"):
            move("review", r)
        r = move("backlog", r)
        with self.assertRaisesRegex(ValueError, "In Progress"):
            self.call("claim", slots=2)
        r = move("in_progress", r)
        for n in range(4):
            (job,) = self.call("claim", slots=1)["assignments"]
            pending = self.submit(job, session=f"fresh-{n}")
            state = self.call("verify", ticket=job["ticket"], proof=self.proof(pending), cost=0)
        with self.assertRaisesRegex(ValueError, "integration"):
            move("review", r)
        final = state["integration"]
        self.call("integrate", ticket=final["ticket"], proof=self.proof(final), cost=0)
        r = move("review", r)
        self.assertEqual(r["document"]["stories"][0]["status"], "review")
        (self.repo / "out-1.txt").write_text("new target")
        with self.assertRaisesRegex(ValueError, "integration"):
            stories(self.repo, "finish", dict(storyIds=[self.q]), r["storeSha256"])

    def test_full_story_checklist_early_exit_verifies_zero_out_of_96(self):
        self.plan = fixture(96)
        self.plan["route"] = ["whole"]
        (job,) = self.start()
        self.assertEqual(len(job["checks"]), 96)
        result = self.call("stop", ticket=job["ticket"], session="one", cost=1, reason="all OPEN")
        self.assertEqual(result["verifiedChecks"], 0)
        self.assertEqual(result["totalChecks"], 96)
        self.assertEqual(result["states"], {"root": "escalate"})
        self.assertFalse(result["integrated"])

    def test_unconfirmed_exit_still_counts_against_host_slots(self):
        from aim_quality.task_queue import drive

        self.call("create", plan=self.plan)

        def lost(job):
            raise TimeoutError("unknown state")

        state = drive(self.repo, self.q, slots=1, worker=lost, review=self.fail)
        self.assertEqual(state["starts"], 1)
        self.assertEqual(state["unconfirmed"], [state["running"][0]["ticket"]])
        self.assertEqual(state["states"]["t2"], "ready")
        self.assertEqual(drive(self.repo, self.q, slots=1, worker=lost, review=self.fail)["starts"], 1)

    def test_old_unblock_cannot_release_a_different_attempt(self):
        a, _ = self.start()
        self.call("stop", ticket=a["ticket"], session="s1", cost=1, blocked=True, reason="input missing")
        self.call("unblock", task=a["id"], ticket=a["ticket"])
        (b,) = self.call("claim", slots=1)["assignments"]
        self.call("stop", ticket=b["ticket"], session="s2", cost=1, blocked=True, reason="quota")
        with self.assertRaises(ValueError):
            self.call("unblock", task=a["id"], ticket=a["ticket"])
        with self.assertRaises(ValueError):
            self.call("unblock", task=a["id"])
        self.assertEqual(self.call("history")["states"]["t1"], "blocked")
        self.call("unblock", task=b["id"], ticket=b["ticket"])
        self.assertEqual(self.call("claim", slots=1)["assignments"][0]["attempt"], 3)

    def test_unknown_exit_is_held_and_other_work_continues(self):
        from aim_quality.task_queue import drive

        self.call("create", plan=self.plan)

        def worker(job):
            if job["id"] == "t1":
                raise ConnectionError("lost session")
            (self.repo / job["writes"][0]).write_text("result")
            return dict(action="submit", choice=job["choice"], session=job["ticket"], cost=1)

        def review(item):
            return dict(action="verify", proof=self.proof(item), cost=0)

        state = drive(self.repo, self.q, slots=2, worker=worker, review=review)
        self.assertEqual(state["verified"], 1)
        self.assertEqual(state["starts"], 2)
        self.assertEqual(len(state["running"]), 1)
        self.assertEqual(state["unconfirmed"], [state["running"][0]["ticket"]])
        self.assertFalse(self.call("claim", slots=2)["assignments"])

    def test_stale_pending_claim_releases_other_queue(self):
        self.call("create", plan=self.plan)
        job = self.call("claim", slots=1)["assignments"][0]
        self.submit(job)
        self.plan["id"] = self.q = "second"
        self.call("create", plan=self.plan)
        self.assertEqual(self.call("history")["states"]["t1"], "occupied")
        (self.repo / job["writes"][0]).write_text("changed")
        self.assertEqual(self.call("status")["states"]["t1"], "ready")
        self.assertEqual(len(self.call("claim", slots=2)["assignments"]), 2)

    def test_changed_target_during_final_review_records_cost_without_applying_verdict(self):
        from aim_quality.task_queue import drive

        self.plan["modelPool"]["budget"]["maxStarts"] = 4
        self.call("create", plan=self.plan)

        def worker(job):
            (self.repo / job["writes"][0]).write_text("candidate")
            return dict(action="submit", choice=job["choice"], session=job["ticket"], cost=1)

        def review(item):
            if "id" in item:
                return dict(action="verify", proof=self.proof(item), cost=1)
            (self.repo / "out-1.txt").write_text("changed during integration")
            return dict(action="rework", task="t2", reason="no longer current", cost=3)

        result = drive(self.repo, self.q, slots=2, worker=worker, review=review)
        self.assertFalse(result["integrated"])
        self.assertEqual(result["states"]["t2"], "verified")
        history = self.call("history")
        self.assertEqual(history["cost"], "11")
        self.assertEqual(history["reviewCost"], "7")
        self.assertTrue(history["reviews"][0]["stale"])
        self.assertEqual(history["integrationFailures"], 0)

    def test_review_interruption_drains_unrelated_worker(self):
        from threading import Event
        from aim_quality.task_queue import drive

        self.plan["modelPool"]["budget"]["maxStarts"] = 2
        for stale in (True, False):
            with self.subTest(stale=stale):
                self.repo = self.repo / "work"
                self.repo.mkdir()
                self.call("create", plan=self.plan)
                reviewed = Event()

                def worker(job):
                    if job["id"] == "t2":
                        self.assertTrue(reviewed.wait(5))
                    (self.repo / job["writes"][0]).write_text("candidate")
                    return dict(action="submit", choice=job["choice"], session=job["ticket"], cost=1)

                def review(item):
                    if not reviewed.is_set():
                        reviewed.set()
                        if not stale:
                            raise TimeoutError("review disconnected")
                        (self.repo / "out-1.txt").write_text("changed")
                        return dict(action="reject", reason="target changed", cost=1)
                    return dict(action="verify", proof=self.proof(item), cost=0)

                result = drive(self.repo, self.q, slots=2, worker=worker, review=review)
                history = self.call("history")
                self.assertFalse(history["running"])
                self.assertEqual(history["cost"], "3" if stale else "2")
                if stale:
                    self.assertEqual(history["attempts"][0]["status"], "stale")
                    self.assertEqual(history["states"]["t2"], "verified")
                else:
                    self.assertEqual(len(result["pending"]), 2)
                    self.assertEqual(result["unconfirmed"], [history["attempts"][0]["ticket"]])

    def test_cross_queue_writer_exclusion(self):
        self.start()
        self.plan["id"] = self.q = "another"
        self.call("create", plan=self.plan)
        self.assertFalse(self.call("claim", slots=4)["assignments"])

    def test_declared_overhead_and_reviewer_are_counted(self):
        a, b = self.start()
        item = self.submit(a)
        path = self.proof(item)
        self.call("verify", ticket=a["ticket"], proof=path, cost=2)
        state = self.call("overhead", eventId="coord-1", cost=3)
        self.assertEqual(state["cost"], "6")
        self.assertEqual(self.call("overhead", eventId="coord-1", cost=3)["cost"], "6")
        with self.assertRaises(ValueError):
            self.call("overhead", eventId="coord-1", cost=4)

    def test_wrong_or_partial_proof_and_late_source_rejected(self):
        a, b = self.start()
        item = self.submit(a)
        for value in [True, {"passed": True, "observation": ""}, {"passed": 1, "observation": "OK"}]:
            with self.assertRaises(ValueError):
                self.call(
                    "verify",
                    ticket=a["ticket"],
                    proof=self.proof(item, checks=dict.fromkeys(item["checks"], value)),
                    cost=1,
                )
        path = self.proof(item)
        (self.repo / a["writes"][0]).write_text("different")
        with self.assertRaises(ValueError):
            self.call("verify", ticket=a["ticket"], proof=path, cost=1)
        self.assertFalse(self.call("status")["pending"])
        self.assertEqual(self.call("status")["verified"], 0)

    def test_holds_untrusted_paths(self):
        outside = self.repo / "outside"
        outside.mkdir()
        (self.repo / ".aim").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.call("create", plan=self.plan)
        self.assertFalse(list(outside.iterdir()))

    def test_stale_inputs_hold_slot_until_confirmed_stop(self):
        self.plan["tree"]["children"][0]["reads"] = ["baseline"]
        (self.repo / "baseline").write_text("v1")
        a, b = self.start()
        (self.repo / "baseline").write_text("v2")
        self.assertTrue(self.call("status")["running"][0]["obsolete"])
        self.assertEqual(self.call("claim", slots=4)["assignments"], [])
        state = self.call("submit", session="stale", ticket=a["ticket"], cost=1, choice=a["choice"])
        self.assertFalse(state["pending"])
        (retry,) = self.call("claim", slots=1)["assignments"]
        self.assertNotEqual(a["inputs"], retry["inputs"])

    def test_simultaneous_workers_and_dependency_order(self):
        import threading
        from aim_quality.task_queue import drive

        barrier = threading.Barrier(2, timeout=5)
        verified = set()
        self.call("create", plan=self.plan)

        def worker(job):
            self.assertTrue(set(job["dependsOn"]) <= verified)
            if not job["dependsOn"]:
                barrier.wait()
            (self.repo / job["writes"][0]).write_text(job["id"])
            return dict(action="submit", session=job["ticket"], choice=job["choice"], cost=1)

        def review(item):
            if "id" in item:
                verified.add(item["id"])
            return dict(action="verify" if "id" in item else "integrate", proof=self.proof(item), cost=1)

        result = drive(self.repo, self.q, slots=2, worker=worker, review=review)
        self.assertTrue(result["integrated"])
        self.assertEqual(result["peak"], 2)
        self.assertEqual(result["verifiedChecks"], 4)

    def test_equivalent_unicode_paths_share_one_claim(self):
        nodes = self.plan["tree"]["children"]
        nodes[0]["writes"] = ["caf\u00e9.txt"]
        nodes[1]["writes"] = ["cafe\u0301.txt"]
        with self.assertRaisesRegex(ValueError, "one owner"):
            plan_tasks(self.plan)

    def test_hardlinked_outputs_cannot_be_assigned_to_two_writers(self):
        import os

        first = self.repo / "out-1.txt"
        first.write_text("preserve")
        os.link(first, self.repo / "out-2.txt")
        self.assertEqual(self.start(), [])
        self.assertEqual(self.call("status")["starts"], 0)
        (self.repo / "out-2.txt").unlink()
        self.assertEqual(len(self.call("claim", slots=2)["assignments"]), 2)
        self.assertEqual(first.read_text(), "preserve")

    def test_hardlink_after_claim_invalidates_only_its_output(self):
        import os

        a, b = self.start()
        item = self.submit(a)
        path = self.repo / a["writes"][0]
        os.link(path, self.repo / "shared")
        with self.assertRaises(ValueError):
            self.call("verify", ticket=item["ticket"], proof=self.proof(item), cost=1)
        state = self.call("status")
        self.assertFalse(state["pending"])
        self.assertEqual([j["id"] for j in self.call("claim", slots=1)["assignments"]], [])
        self.assertEqual(state["running"][0]["ticket"], b["ticket"])

    def test_symlink_output_cannot_be_dispatched(self):
        (self.repo / "out-1.txt").symlink_to(self.repo / "other")
        (b,) = self.start()
        self.assertEqual(b["id"], "t2")

    def test_restart_across_cli_processes_and_stale_ticket(self):
        cli = ROOT / "skills/agile-iteration-method/scripts/aim_orchestrate.py"

        def cmd(action, **extra):
            result = subprocess.run(
                [sys.executable, str(cli), "tasks", "--repo", str(self.repo)],
                input=json.dumps(dict(id=self.q, action=action, **extra)),
                capture_output=True,
                text=True,
                check=True,
            )
            return json.loads(result.stdout)

        cmd("create", plan=self.plan)
        (job,) = cmd("claim", slots=1)["assignments"]
        self.assertEqual(cmd("status")["running"][0]["ticket"], job["ticket"])
        cmd("stop", ticket=job["ticket"], reason="confirmed stopped", session="lost", cost=1)
        (retry,) = cmd("claim", slots=1)["assignments"]
        self.assertNotEqual(job["ticket"], retry["ticket"])
        self.assertEqual(retry["feedback"], "confirmed stopped")
        self.assertEqual(cmd("history")["starts"], 2)

    def test_clean_hierarchy_keeps_all_cases(self):
        for count in (1, 6):
            result = simulate(count)
            self.assertTrue(result["integrated"])
            self.assertEqual(result["verified"], count)
            self.assertEqual(result["verifiedChecks"], 96)
            self.assertEqual(result["starts"], count)
            self.assertEqual(result["modelCalls"], 0)
