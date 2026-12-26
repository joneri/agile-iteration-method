"""Activity is independent of delivery phase. All cases use disposable ledgers."""
import json
import subprocess
import sys
import unittest
from collections import Counter

import test_aim_graph as graph
import test_aim_stories as fixtures
from aim_stories import FILE, project_story_board


def seed(case):
    """33 in progress, 22 deliveries, 7 outstanding receipts across 5 deliveries."""
    expected = {}
    for i, size in enumerate([11] + [1]*4 + [2] + [1]*16):
        did = f"DI-{i}"
        ids = [f"US-{i}-{j}" for j in range(size)]
        status = ("unknown" if i < 5 else "pending_rework" if i < 12 else
                  "failed" if i < 17 else "queued" if i < 21 else "blocked")
        expected.update(dict.fromkeys(ids, status))
        case.mutate("import", dict(stories=[
            dict(case.request["stories"][0], id=sid, title=f"Work item {i+1}.{j+1}", priority=i+1)
            for j, sid in enumerate(ids)]))
        writers = [dict(graph.activity(f"W{j}", [f"work{i}-{j}.py"]), storyIds=ids)
                   for j in range(3 if i == 0 else 1)]
        review = dict(graph.activity("R", [w["paths"][0] for w in writers],
                                     [w["id"] for w in writers], "review"), storyIds=ids)
        plan = dict(version=1, delegationAllowed=True, maxWorkers=3,
                    parallelBenefit="Disjoint files", activities=writers+[review])
        case.mutate("plan", dict(id=did, title=f"Delivery {i}", goal="Restore orders",
                                 storyIds=ids, planEvidence=[case.plan_evidence], executionPlan=plan))
        case.mutate("approve", dict(deliveryId=did, authority=case.authority(
            case.document["deliveries"][-1]["scopeSha256"])))
        if i < 17:
            for writer in writers:
                target = dict(deliveryId=did, activityId=writer["id"], session=did+writer["id"])
                case.mutate("activity", dict(target, status="running"))
                if status == "pending_rework":
                    path = writer["paths"][0]
                    (case.repo/path).write_text("Original output")
                    case.mutate("activity", dict(target, attempt=1, status="completed",
                                                 sourcePaths=[path], evidence=[case.evidence]))
                elif i >= 5:
                    case.mutate("activity", dict(target, attempt=1, status="failed", reason="Build failed"))
        if status == "pending_rework":
            case.mutate("rework", dict(deliveryId=did, reason="Correct the output"))
        if status == "blocked":
            case.mutate("block", dict(deliveryId=did, reason="Missing input"))
    return expected


class ActivityTests(unittest.TestCase):
    setUp = fixtures.StoryDeliveryTests.setUp
    mutate = fixtures.StoryDeliveryTests.mutate
    artifact = fixtures.StoryDeliveryTests.artifact
    authority = fixtures.StoryDeliveryTests.authority

    def test_reference_case(self):
        expected = seed(self)
        before = (self.repo / FILE).read_bytes()
        board = project_story_board(self.repo)
        self.assertFalse(any(s["column"] == "in_progress" for s in board["stories"]))
        cards = [s for s in board["stories"] if s["column"] == "backlog" and s["id"] in expected]
        self.assertEqual(len(cards), 33)
        self.assertEqual(len(board["deliveries"]), 22)
        self.assertEqual(Counter(expected.values()), dict(unknown=15, pending_rework=8,
                                                         failed=5, queued=4, blocked=1))
        self.assertEqual({s["id"]: s.get("activity", {}).get("status") for s in cards}, expected)
        report = board["activityReport"]
        self.assertEqual(report["active"], dict(agents=None, activities=0, stories=0, deliveries=0))
        self.assertEqual(report["registered"], dict(activities=7, stories=15, deliveries=5))
        self.assertEqual(len(report["diagnostics"]), 7)
        raw = subprocess.check_output([sys.executable, str(graph.ROOT/"scripts/aim_stories.py"),
                                       "--repo", str(self.repo), "activity-status"])
        self.assertEqual(json.loads(raw), report)
        self.assertEqual((self.repo / FILE).read_bytes(), before)


class SignalTests(unittest.TestCase):
    setUp = graph.GraphTests.setUp
    mutate = graph.GraphTests.mutate
    artifact = graph.GraphTests.artifact
    authority = graph.GraphTests.authority
    plan_graph = graph.GraphTests.plan_graph
    start = graph.GraphTests.start
    finish = graph.GraphTests.finish
    unchanged_failure = graph.GraphTests.unchanged_failure

    def test_confirm_and_expire(self):
        from datetime import datetime, timedelta, timezone
        from aim_quality.progress import activity_report, activity_target
        self.plan_graph()
        self.start("A")
        d = self.document["deliveries"][0]
        identity = activity_target(d, d["activityReceipts"][0])
        stamp = datetime.now(timezone.utc)
        request = dict(identity, operationId="beat1", event="heartbeat",
                       data=dict(source="host", agentId="host/agent-1", observedAt=stamp.isoformat()))
        self.unchanged_failure("worker-event", dict(request, session="other"), "exact")
        self.mutate("worker-event", request)
        self.unchanged_failure("worker-event", dict(request, operationId="beat2"), "increasing")
        board = project_story_board(self.repo)
        self.assertEqual(board["activityReport"]["active"],
                         dict(agents=1, stories=1, activities=1, deliveries=1))
        self.assertEqual(board["stories"][0]["activity"]["status"], "working")
        expired = activity_report(self.document, self.token, now=stamp+timedelta(minutes=5))
        self.assertEqual(expired["stories"]["US-BUYER"]["status"], "stale")
        self.assertEqual(expired["registered"]["activities"], 1)
        self.assertEqual(expired["active"]["activities"], 0)
        self.finish("A", "contract.py")
        self.unchanged_failure("worker-event", dict(request, operationId="beat3"), "exact")

    def test_parallel_long_work_and_expired_reservation(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        from aim_quality.progress import activity_report, activity_target
        plan = graph.diamond()
        plan["activities"].append(graph.activity("E", ["ui.py"]))
        plan["activities"][3]["dependsOn"].append("E")
        self.plan_graph(plan)
        self.start("A")
        self.finish("A", "contract.py")
        self.start("B")
        self.start("C")
        delivery = self.document["deliveries"][0]
        later = datetime.now(timezone.utc) + timedelta(days=1)
        before = activity_report(self.document, self.token, now=later)
        self.assertEqual(before["stories"]["US-BUYER"]["status"], "stale")
        self.assertNotIn("E", project_story_board(self.repo)["executionGraph"]["recommendedIds"])
        self.unchanged_failure("activity", dict(deliveryId="DI-1", activityId="E", session="other",
                                               status="running"), "capacity|overlaps")
        with patch("aim_stories.now", return_value=later.isoformat()):
            for i, receipt in enumerate(delivery["activityReceipts"][1:]):
                identity = activity_target(delivery, receipt)
                self.mutate("worker-event", dict(identity, event="heartbeat", operationId=f"signal{i}",
                            data=dict(source="host", agentId=f"local/agent{i}", observedAt=later.isoformat())))
        after = activity_report(self.document, self.token, now=later)
        self.assertEqual(after["active"], dict(agents=2, stories=1, activities=2, deliveries=1))
        self.assertEqual(after["stories"]["US-BUYER"]["lastConfirmedAt"], later.isoformat())

    def test_preview_stop_and_new_session(self):
        from aim_stories import now, StoryError, execute
        self.plan_graph()
        self.start("A")
        report = project_story_board(self.repo)["activityReport"]
        target = report["diagnostics"][0]["stopPreview"]["target"]
        stop = dict(target, event="stopped", operationId="confirm", data=dict(
            source="host", reason="Session ended", state="terminated", writerStopped=True))
        self.unchanged_failure("worker-event", dict(stop, data=dict(stop["data"], writerStopped=False)), "host")
        self.mutate("block", dict(deliveryId="DI-1", reason="Missing input"))
        with self.assertRaisesRegex(StoryError, "Stale"):
            execute(self.repo, "worker-event", stop, report["storeSha256"])
        self.mutate("worker-event", stop)
        self.assertEqual(self.document["deliveries"][0]["status"], "blocked")
        self.mutate("unblock", dict(deliveryId="DI-1", reason="Input available"))
        self.assertEqual(project_story_board(self.repo)["stories"][0]["activity"]["status"], "interrupted")
        self.assertEqual(self.start("A", "replacement"), 2)
        self.unchanged_failure("worker-event", dict(target, event="heartbeat", operationId="late",
                               data=dict(source="worker", observedAt=now())), "exact")
        self.unchanged_failure("worker-event", dict(stop, operationId="late-stop"), "exact")
        self.assertEqual(len(self.document["deliveries"][0]["activityReceipts"]), 2)
        self.assertIsNone(project_story_board(self.repo)["stories"][0]["activity"]["lastConfirmedAt"])

    def test_review_and_owner(self):
        case = fixtures.StoryDeliveryTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.approve()

        def states():
            return {a["status"] for a in project_story_board(case.repo)["activityReport"]["stories"].values()}

        self.assertEqual(states(), {"queued"})
        case.mutate("review", dict(deliveryId="DI-1", bindings=[case.binding]))
        self.assertEqual(states(), {"waiting_review"})
        case.mutate("validate", dict(deliveryId="DI-1", evidence=[case.evidence]))
        self.assertEqual(states(), {"waiting_validation"})
        case.mutate("acceptance", dict(deliveryId="DI-1", evidence=[case.evidence],
                                      criteria=case.criterion_evidence()))
        self.assertEqual(states(), {"waiting_owner"})
        before = (case.repo / FILE).read_bytes()
        case.mutate("accept", dict(deliveryId="DI-1", authority=case.authority(
            case.document["deliveries"][0]["acceptanceSha256"], case.acceptance)))
        self.assertEqual(states(), set())
        self.assertNotEqual((case.repo / FILE).read_bytes(), before)

    def test_invalidated_output_is_not_ready_for_review(self):
        self.plan_graph()
        for key, path in (("A", "contract.py"), ("B", "ui.py"), ("C", "storage.py")):
            self.start(key)
            self.finish(key, path)
        self.assertEqual(project_story_board(self.repo)["stories"][0]["activity"]["status"], "waiting_review")
        (self.repo/"contract.py").write_text("New contract")
        board = project_story_board(self.repo)
        self.assertEqual({a["status"] for a in board["executionGraph"]["activities"]}, {"stale"})
        activity = board["stories"][0]["activity"]
        self.assertEqual(activity["status"], "stale")
        self.assertIn("evidence", activity["nextAction"])
        report = json.loads(subprocess.check_output([sys.executable, str(graph.ROOT/"scripts/aim_stories.py"),
                                                     "--repo", str(self.repo), "activity-status"]))
        self.assertEqual(report, board["activityReport"])

    def test_older_writer_survives_a_superseding_failed_receipt(self):
        import hashlib
        from aim_quality.graph import _claims
        self.plan_graph()
        self.start("A")
        delivery = self.document["deliveries"][0]
        later = dict(delivery["activityReceipts"][0], session="second", attempt=2,
                     status="failed", reason="Second attempt ended")
        delivery["activityReceipts"].append(later)
        payload = json.dumps(self.document).encode()
        (self.repo/FILE).write_bytes(payload)
        self.token = hashlib.sha256(payload).hexdigest()
        board = project_story_board(self.repo)
        self.assertTrue(board["valid"], board["issues"])
        self.assertEqual(board["activityReport"]["registered"]["activities"], 1)
        self.assertNotIn("A", board["executionGraph"]["recommendedIds"])
        self.assertEqual([a["id"] for a in _claims(delivery)], ["A"])
        self.unchanged_failure("activity", dict(deliveryId="DI-1", activityId="A", status="running",
                                               session="third"), "running|holds")
        target = board["activityReport"]["diagnostics"][0]["stopPreview"]["target"]
        self.assertEqual(target["attempt"], 1)
        self.mutate("worker-event", dict(target, event="stopped", operationId="confirmed-older-stop",
                    data=dict(source="host", state="terminated", writerStopped=True, reason="Host exited")))
        receipts = self.document["deliveries"][0]["activityReceipts"]
        self.assertEqual(receipts[0]["hostStop"], "terminated")
        self.assertEqual(receipts[1], later)
        self.assertEqual(project_story_board(self.repo)["activityReport"]["registered"]["activities"], 0)
