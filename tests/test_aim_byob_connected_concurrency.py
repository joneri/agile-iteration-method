"""Offline concurrency, recovery and provider capability limits for Universal BYOB."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import shutil
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import aim_stories as ledger
from aim_byob_connected import connected

SCOPE = dict(connection="workshop", source="west",
             capabilities=["read", "list", "create", "update", "transition", "comment"])
ROW = dict(id=45, title="Wind", body="Keep the sail", revision="v1",
           state="Queue", url="https://work.example/items/45")
READY = dict(persona="Sailor", need="View wind", benefit="Stay safe", priority=1,
             acceptanceCriteria=[dict(id="AC-1", text="Wind is shown.")])
CONFIG = dict(origin="https://work.example", samples=[ROW],
              statusMapping={"backlog": "Queue", "in_progress": "Working", "done": "Sent"})


class PreconditionFailed(Exception):
    """The provider guarantees that this request made no write."""


class ResponseLost(TimeoutError):
    """The caller cannot tell whether the provider committed the request."""


class FakeProvider:
    """Atomic individual writes, deterministic revisions and explicit fault injection.

    Conditional mode checks the revision from the reserved action atomically.
    The item revision covers all operations, including comments, by default.
    Some real providers do not offer such strong revisions.
    Creation has no existing item revision and no uniqueness/idempotency key.
    """
    def __init__(self, conditional, *, comment_changes_revision=True):
        self.conditional = conditional
        self.comment_changes_revision = comment_changes_revision
        self.rows = {45: deepcopy(ROW)}
        self.discussions = {45: []}
        self.writes = []
        self.next_id = 46

    def read(self, uid=45):
        return deepcopy(self.rows[int(uid)])

    def list_rows(self):
        return deepcopy(list(self.rows.values()))

    def comments(self, uid=45):
        return list(self.discussions[int(uid)])

    def _bump(self, uid):
        self.rows[uid]["revision"] = "v" + str(int(self.rows[uid]["revision"][1:]) + 1)

    def human_edit(self, uid=45, **changes):
        self.rows[uid].update(changes)
        self._bump(uid)

    def write(self, action, *, lose_response=False):
        op = action["op"]
        if op == "create":
            uid = self.next_id
            self.next_id += 1
            self.rows[uid] = dict(id=uid, title=action["title"], body=action["body"],
                                  state=action.get("state", "Queue"), revision="v1",
                                  url=f"https://work.example/items/{uid}")
            self.discussions[uid] = []
        else:
            uid = int(action["uid"])
            if self.conditional and action["revision"] != self.rows[uid]["revision"]:
                raise PreconditionFailed("Atomic revision mismatch; no write occurred.")
            if op == "update":
                self.rows[uid].update(title=action["title"], body=action["body"])
            elif op == "transition":
                self.rows[uid]["state"] = action["state"]
            elif op == "comment":
                self.discussions[uid].append(action["body"])
            else:
                raise AssertionError(f"Unexpected operation: {op}")
            if op != "comment" or self.comment_changes_revision:
                self._bump(uid)
        self.writes.append((op, uid))
        if lose_response:
            raise ResponseLost("The request committed, but its response was lost.")
        return self.read(uid)


class Client:
    """Only real AIM calls, with a private temporary ledger."""
    def __init__(self, repo):
        self.repo = repo

    def call(self, op, **args):
        return connected(self.repo, dict(SCOPE, op=op, **args))

    def apply(self, op, **args):
        preview = self.call(op, **args)
        return self.call(op, apply=preview["previewSha256"], **args)

    def link(self, *, ready=False):
        self.apply("discover", **CONFIG)
        args = {"requirements": READY} if ready else {}
        return self.apply("pull", row=ROW, **args)["storyId"]

    def new_story(self, sid="US-NEW"):
        doc, sha = ledger.load(self.repo)
        story = dict(READY, id=sid, epicId=doc["epics"][0]["id"],
                     title="New sail", status="ready")
        ledger.execute(self.repo, "import", dict(stories=[story]), sha)
        return sid

    def pending(self):
        return self.call("status")["pending"]

    def receipts(self):
        return ledger.load(self.repo)[0]["backlogConnections"][0]["receipts"]

    def verify(self, result, row, **args):
        return self.call("verify", operationId=result["operationId"], row=row, **args)

    def cancel(self, result, **evidence):
        return self.apply("cancel", operationId=result["operationId"],
                          notApplied=True, reason="Provider definitively rejected the request.",
                          **evidence)


class Concurrency(unittest.TestCase):
    def setUp(self):
        # Fail fast if a test accidentally tries a legacy network path.
        for method in ("get_item", "list_items", "apply_action", "_target"):
            guard = patch("aim_byob_remote." + method,
                          side_effect=AssertionError("External transport forbidden"))
            guard.start()
            self.addCleanup(guard.stop)

    def client(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Client(Path(tmp.name))

    def clone_client(self, original):
        other = self.client()
        shutil.copytree(original.repo / ".aim", other.repo / ".aim")
        return other

    def reserve(self, client, sid, remote, op):
        row = remote.read()
        if op == "update":
            args = dict(storyId=sid, row=row, title="Agent title", body="Agent body")
            story = ledger._by_id(ledger.load(client.repo)[0], "stories", sid)
            if story["status"] == "ready":
                args["requirements"] = READY
        elif op == "transition":
            ledger.execute(client.repo, "move", dict(storyIds=[sid], column="in_progress"),
                           ledger.load(client.repo)[1])
            args = dict(storyId=sid, row=row)
        elif op == "comment":
            args = dict(storyId=sid, row=row, summary="Checked")
        elif op == "create":
            args = dict(storyId=sid)
        else:
            raise AssertionError(op)
        result = client.apply(op, **args)
        self.assertTrue(result["dispatch"])
        if op != "create":
            self.assertEqual(result["action"]["revision"], row["revision"])
        return result, args

    def assert_pending(self, client, result):
        self.assertEqual([p["operationId"] for p in client.pending()],
                         [result["operationId"]])
        self.assertNotIn(result["operationId"], client.receipts())

    def assert_verified(self, client, result, row, **kwargs):
        self.assertTrue(client.verify(result, row, **kwargs)["verified"])
        self.assertEqual(client.pending(), [])
        self.assertIn(result["operationId"], client.receipts())

    def test_same_checkout_two_agents_only_one_dispatch(self):
        # Both enter real ledger.execute with the same token; the real file
        # lock and CAS decide the winner. No timing sleeps and no mocked lock.
        client = self.client()
        sid = client.link()
        args = [dict(storyId=sid, row=ROW, title=title, body="Changed")
                for title in ("Agent A", "Agent B")]
        previews = [client.call("update", **a) for a in args]
        self.assertTrue(all(not p["dispatch"] for p in previews))
        real_execute = ledger.execute
        barrier = Barrier(2, timeout=10)

        def synchronized_execute(*a, **kw):
            barrier.wait()
            return real_execute(*a, **kw)

        def submit(i):
            try:
                return client.call("update", apply=previews[i]["previewSha256"], **args[i])
            except ValueError as exc:
                return exc

        with patch.object(ledger, "execute", side_effect=synchronized_execute):
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(submit, (0, 1)))
        winners = [r for r in results if isinstance(r, dict)]
        rejects = [r for r in results if isinstance(r, ValueError)]
        self.assertEqual(len(winners), 1, results)
        self.assertEqual(len(rejects), 1, results)
        self.assertIn("Stale product backlog digest", str(rejects[0]))
        self.assertTrue(winners[0]["dispatch"])
        self.assert_pending(client, winners[0])
        for a in args:
            retry = client.apply("update", **a)
            self.assertFalse(retry["dispatch"])
            self.assertIsNone(retry["action"])
            self.assertEqual(retry["operationId"], winners[0]["operationId"])
        # Successful retry is verification, not a second write.
        remote = FakeProvider(True)
        row = remote.write(winners[0]["action"])
        self.assertEqual(len(remote.writes), 1)
        self.assert_verified(client, winners[0], row)

    def test_distinct_stories_can_hold_independent_pending_writes(self):
        client, remote = self.client(), FakeProvider(True)
        sid_a = client.link()
        remote.rows[46] = dict(ROW, id=46, title="Second", url="https://work.example/items/46")
        remote.discussions[46] = []
        sid_b = client.apply("pull", row=remote.read(46))["storyId"]
        a = client.apply("update", storyId=sid_a, row=remote.read(),
                         title="A", body="A")
        b = client.apply("update", storyId=sid_b, row=remote.read(46),
                         title="B", body="B")
        self.assertTrue(a["dispatch"] and b["dispatch"])
        self.assertEqual({p["operationId"] for p in client.pending()},
                         {a["operationId"], b["operationId"]})
        # Complete in the opposite order to reservation.
        self.assertTrue(client.verify(b, remote.write(b["action"]))["verified"])
        self.assertEqual([p["operationId"] for p in client.pending()], [a["operationId"]])
        self.assert_verified(client, a, remote.write(a["action"]))
        self.assertEqual(set(client.receipts()), {a["operationId"], b["operationId"]})

    def test_human_edit_before_preview_is_rejected_if_requirements_changed(self):
        for conditional in (False, True):
            with self.subTest(conditional=conditional):
                remote, client = FakeProvider(conditional), self.client()
                sid = client.link()
                remote.human_edit(body="Human requirement")
                with self.assertRaisesRegex(ValueError, "Changed requirements"):
                    client.call("update", storyId=sid, row=remote.read(),
                                title="Agent", body="Agent body")
                self.assertEqual(client.pending(), [])
                self.assertEqual(remote.writes, [])

    def test_human_edit_after_final_read_conditional_write_preserves_change(self):
        for op, human in (("update", {"body": "Human requirement"}),
                          ("transition", {"state": "Human review", "body": "Human requirement"}),
                          ("comment", {"body": "Human requirement"})):
            with self.subTest(op=op):
                remote, client = FakeProvider(True), self.client()
                sid = client.link(ready=(op == "transition"))
                result, _ = self.reserve(client, sid, remote, op)
                self.assertEqual(remote.read()["revision"], result["action"]["revision"])
                remote.human_edit(**human)  # after the final host read
                with self.assertRaises(PreconditionFailed):
                    remote.write(result["action"])
                self.assertEqual(remote.writes, [])
                for k, v in human.items():
                    self.assertEqual(remote.read()[k], v)
                self.assert_pending(client, result)

    def test_characterizes_lost_human_update_without_conditional_write(self):
        remote, client = FakeProvider(False), self.client()
        sid = client.link()
        result, _ = self.reserve(client, sid, remote, "update")
        self.assertEqual(remote.read()["revision"], result["action"]["revision"])
        remote.human_edit(body="Do not remove the human requirement")
        row = remote.write(result["action"])
        self.assertEqual(row["body"], "Agent body")  # human edit lost
        self.assert_verified(client, result, row)  # real AIM accepts final result
        self.assertEqual(len(remote.writes), 1)

    def test_characterizes_overwritten_human_state_without_conditional_write(self):
        remote, client = FakeProvider(False), self.client()
        sid = client.link(ready=True)
        result, _ = self.reserve(client, sid, remote, "transition")
        self.assertEqual(remote.read()["revision"], result["action"]["revision"])
        remote.human_edit(state="Human review")
        row = remote.write(result["action"])
        self.assertEqual(row["state"], "Working")
        self.assert_verified(client, result, row)

    def test_nonconditional_comment_does_not_overwrite_changed_requirements(self):
        remote, client = FakeProvider(False), self.client()
        sid = client.link()
        result, _ = self.reserve(client, sid, remote, "comment")
        self.assertEqual(remote.read()["revision"], result["action"]["revision"])
        remote.human_edit(body="Human requirement")
        row = remote.write(result["action"])
        self.assertEqual(row["body"], "Human requirement")
        self.assertEqual(remote.comments(), [result["action"]["body"]])
        with self.assertRaisesRegex(ValueError, "Remote requirements changed"):
            client.verify(result, row, comments=remote.comments())
        self.assert_pending(client, result)

    def test_definite_conflict_blocks_stale_work_until_mapped_pull(self):
        for conditional in (False, True):
            with self.subTest(conditional=conditional):
                remote, client = FakeProvider(conditional), self.client()
                sid = client.link(ready=True)
                move = dict(ledger.board_summary(client.repo, [sid])["move"], column="in_progress")
                result, args = self.reserve(client, sid, remote, "update")
                remote.human_edit(body="Show gusts")
                if conditional:
                    with self.assertRaises(PreconditionFailed):
                        remote.write(result["action"])
                    reason = "Atomic precondition failed without writing."
                else:
                    self.assertNotEqual(remote.read()["revision"], result["action"]["revision"])
                    reason = "Stopped before sending on revision mismatch."
                client.apply("cancel", operationId=result["operationId"], row=remote.read(),
                             notApplied=True, reason=reason)
                resumed = Client(client.repo)
                self.assertEqual(resumed.pending(), [])
                self.assertEqual(resumed.receipts(), {})
                self.assertEqual(resumed.call("status")["reconciliation"][sid]["revision"], "v2")
                with self.assertRaisesRegex(ValueError, "reconcile|Reconcile"):
                    ledger.execute(client.repo, "move", move)
                self.assertNotIn("move", ledger.board_summary(client.repo, [sid]))
                with self.assertRaisesRegex(ValueError, "reconcile|Reconcile"):
                    client.apply("update", **args)
                with self.assertRaisesRegex(ValueError, "reconcile|Reconcile"):
                    client.apply("discover", **CONFIG)
                with self.assertRaisesRegex(ValueError, "Stale"):
                    client.apply("pull", row=ROW, requirements=READY)
                with self.assertRaisesRegex(ValueError, "Stale"):
                    client.apply("pull", row=dict(ROW, revision="v2"), requirements=READY)
                with self.assertRaisesRegex(ValueError, "frozen scope"):
                    client.apply("pull", row=remote.read(), keepScope="Skip mapping")
                with self.assertRaisesRegex(ValueError, "explicit mapping"):
                    client.apply("pull", row=remote.read())
                with self.assertRaisesRegex(ValueError, "reconcile|Reconcile"):
                    ledger.execute(client.repo, "move", move)
                remote.human_edit(body="Show gusts in knots")
                mapping = dict(READY, need="Show gusts in knots")
                resumed.apply("pull", row=remote.read(), requirements=mapping)
                saved, _ = ledger.load(client.repo)
                self.assertEqual(saved["backlogLinks"][0]["revision"], "v3")
                self.assertEqual(saved["backlogLinks"][0]["body"], mapping["need"])
                self.assertEqual(saved["stories"][0]["need"], mapping["need"])
                self.assertFalse(client.call("status")["reconciliation"])
                with self.assertRaisesRegex(ValueError, "Story changed"):
                    ledger.execute(client.repo, "move", move)
                fresh = ledger.board_summary(client.repo, [sid])["move"]
                ledger.execute(client.repo, "move", dict(fresh, column="in_progress"))
                self.assertEqual(ledger.load(client.repo)[0]["stories"][0]["status"], "in_progress")
                self.assertEqual(remote.writes, [])

    def test_transition_and_comment_conflicts_keep_effect_checks(self):
        for op in ("transition", "comment"):
            with self.subTest(op=op):
                remote, client = FakeProvider(True), self.client()
                sid = client.link(ready=(op == "transition"))
                result, _ = self.reserve(client, sid, remote, op)
                remote.human_edit(state="Working")
                with self.assertRaises(PreconditionFailed):
                    remote.write(result["action"])
                evidence = dict(row=remote.read())
                if op == "comment":
                    with self.assertRaisesRegex(ValueError, "complete discussion"):
                        client.cancel(result, comments=[], complete=False, **evidence)
                    with self.assertRaisesRegex(ValueError, "complete discussion"):
                        client.cancel(result, comments=[result["action"]["body"]], complete=True, **evidence)
                    evidence.update(comments=[], complete=True)
                else:
                    with self.assertRaisesRegex(ValueError, "Verify the completed transition"):
                        client.cancel(result, **evidence)
                remote.human_edit(body="Show gusts", state="Human review")
                client.cancel(result, **dict(evidence, row=remote.read()))
                self.assertFalse(client.pending())
                self.assertFalse(client.receipts())
                self.assertEqual(remote.writes, [])

    def test_mixed_transition_allows_scope_decision_without_rewriting_active_work(self):
        for op in ("transition", "push"):
            with self.subTest(op=op):
                remote, client = FakeProvider(True), self.client()
                sid = client.link(ready=True)
                ledger.execute(client.repo, "move", dict(storyIds=[sid], column="in_progress"),
                               ledger.load(client.repo)[1])
                before = ledger.load(client.repo)[0]["stories"]
                result = client.apply(op, storyId=sid, row=remote.read())
                remote.human_edit(state=result["action"]["state"], body="Show gusts")
                with self.assertRaises(PreconditionFailed):
                    remote.write(result["action"])
                with self.assertRaisesRegex(ValueError, "Remote requirements changed"):
                    client.verify(result, remote.read())
                client.cancel(result, row=remote.read())
                self.assertFalse(client.pending())
                self.assertFalse(client.receipts())
                self.assertIn(sid, client.call("status")["reconciliation"])
                with self.assertRaisesRegex(ValueError, "active"):
                    client.apply("pull", row=remote.read(), requirements=dict(READY, need="Overwrite"))
                with self.assertRaisesRegex(ValueError, "reconcile|Reconcile"):
                    client.apply("push", storyId=sid, row=ROW)
                with self.assertRaisesRegex(ValueError, "Owner decision"):
                    client.apply("pull", row=remote.read(), keepScope=" ")
                client.apply("pull", row=remote.read(), keepScope="Owner split gusts into separate work.")
                saved, _ = ledger.load(client.repo)
                self.assertEqual(saved["stories"], before)
                self.assertEqual(saved["backlogLinks"][0]["body"], "Show gusts")
                self.assertFalse(client.call("status")["reconciliation"])
                self.assertIsNone(client.apply("push", storyId=sid, row=remote.read())["action"])
                self.assertEqual(remote.writes, [])

    def test_parked_work_cannot_resume_before_scope_decision(self):
        remote, client = FakeProvider(True), self.client()
        sid = client.link(ready=True)
        other = client.new_story()
        for column in ("in_progress", "backlog"):
            ledger.execute(client.repo, "move", dict(storyIds=[sid], column=column),
                           ledger.load(client.repo)[1])
        move = dict(ledger.board_summary(client.repo, [sid])["move"], column="in_progress")
        result, _ = self.reserve(client, sid, remote, "comment")
        remote.human_edit(body="New criterion")
        client.cancel(result, row=remote.read(), comments=[], complete=True)
        with self.assertRaisesRegex(ValueError, "Reconcile"):
            ledger.execute(client.repo, "move", move)
        self.assertNotIn("move", ledger.board_summary(client.repo, [sid]))
        ledger.execute(client.repo, "move", dict(storyIds=[other], column="in_progress"),
                       ledger.load(client.repo)[1])
        decision = "Owner scheduled the new criterion separately."
        client.apply("pull", row=remote.read(), keepScope=decision)
        saved = ledger.load(client.repo)[0]
        record = saved["backlogConnections"][0]["scopeDecisions"][sid]
        self.assertEqual((record["decision"], record["revision"]), (decision, "v2"))
        fresh = ledger.board_summary(client.repo, [sid])["move"]
        ledger.execute(client.repo, "move", dict(fresh, column="in_progress"))
        self.assertEqual(ledger.load(client.repo)[0]["stories"][0]["status"], "in_progress")

    def test_planned_story_cannot_clear_conflict_with_unchanged_mapping(self):
        from test_aim_stories import StoryDeliveryTests

        fixture = StoryDeliveryTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        client, remote = Client(fixture.repo), FakeProvider(True)
        client.apply("discover", **CONFIG)
        mapping = dict(READY, epicId="EPIC-BUY")
        sid = client.apply("pull", row=ROW, requirements=mapping)["storyId"]
        fixture.document, fixture.token = ledger.load(client.repo)
        fixture.mutate("plan", dict(id="DI-1", title="Wind", goal="Show wind",
                                    storyIds=[sid], planEvidence=[fixture.plan_evidence]))
        approval = dict(deliveryId="DI-1",
                        authority=fixture.authority(fixture.document["deliveries"][0]["scopeSha256"]))
        result, _ = self.reserve(client, sid, remote, "comment")
        remote.human_edit(body="Show gusts")
        client.cancel(result, row=remote.read(), comments=[], complete=True)
        with self.assertRaisesRegex(ValueError, "Reconcile"):
            ledger.execute(client.repo, "approve", approval, ledger.load(client.repo)[1])
        with self.assertRaisesRegex(ValueError, "frozen"):
            client.apply("pull", row=remote.read(), requirements=mapping)
        self.assertIn(sid, client.call("status")["reconciliation"])
        client.apply("pull", row=remote.read(), keepScope="Owner retained the wind-only plan.")
        fixture.document, fixture.token = ledger.load(client.repo)
        fixture.mutate("approve", approval)
        self.assertEqual(fixture.document["deliveries"][0]["status"], "in_progress")

    def test_cancelled_attempt_cannot_clear_or_verify_identical_retry(self):
        for op in ("create", "update", "transition", "comment"):
            with self.subTest(op=op):
                remote, client = FakeProvider(True), self.client()
                sid = client.link(ready=(op == "transition"))
                if op == "create":
                    sid = client.new_story()
                first, args = self.reserve(client, sid, remote, op)
                evidence = dict(rows=remote.list_rows(), complete=True) if op == "create" else dict(row=ROW)
                if op == "comment":
                    evidence.update(comments=[], complete=True)
                client.cancel(first, **evidence)
                retry = client.apply(op, **args)
                self.assertTrue(retry["dispatch"])
                self.assertEqual(retry["action"], first["action"])
                self.assertNotEqual(retry["operationId"], first["operationId"])
                with self.assertRaisesRegex(ValueError, "definite non-write|matching dispatch"):
                    client.cancel(first, **evidence)
                row = remote.write(retry["action"])
                details = dict(comments=remote.comments()) if op == "comment" else {}
                with self.assertRaisesRegex(ValueError, "No matching dispatch"):
                    client.verify(first, row, **details)
                self.assert_pending(client, retry)
                self.assert_verified(client, retry, row, **details)
                self.assertTrue(client.verify(retry, row, **details)["replay"])
                if op == "transition":
                    with self.assertRaisesRegex(ValueError, "Stale observation"):
                        client.apply(op, **args)

    def test_legacy_pending_and_receipt_remain_usable(self):
        remote, client = FakeProvider(True), self.client()
        sid = client.link(ready=True)
        result, args = self.reserve(client, sid, remote, "transition")
        # Recreate the 5.7.0 wire format independently of the current ID builder.
        doc, _ = ledger.load(client.repo)
        pending = doc["backlogConnections"][0]["pending"]
        entry = pending.pop(result["operationId"])
        entry.pop("attempt")
        legacy = ledger.digest([sid, entry["storyRevision"], entry["action"], entry["requirements"]])
        pending[legacy] = dict(entry, operationId=legacy)
        path = client.repo / ledger.FILE
        path.write_bytes(ledger._encode_store(doc))
        self.assertEqual(client.pending()[0]["operationId"], legacy)
        client.new_story()
        row = remote.write(result["action"])
        original = dict(result, operationId=legacy)
        self.assert_verified(client, original, row)
        doc, _ = ledger.load(client.repo)
        doc["backlogConnections"][0]["receipts"][legacy].pop("intent", None)
        path.write_bytes(ledger._encode_store(doc))
        self.assertTrue(client.verify(original, row)["replay"])
        with self.assertRaisesRegex(ValueError, "Stale observation"):
            client.apply("transition", **args)

    def test_new_revision_alone_never_proves_non_application(self):
        remote, client = FakeProvider(True), self.client()
        sid = client.link(ready=True)
        result, _ = self.reserve(client, sid, remote, "update")
        remote.human_edit(state="Human review")
        for evidence in (dict(notApplied=False, reason="Timeout"),
                         dict(notApplied=1, reason="Timeout"), dict(notApplied=True, reason=" ")):
            with self.assertRaisesRegex(ValueError, "definite non-write|Non-write evidence"):
                client.apply("cancel", operationId=result["operationId"], row=remote.read(), **evidence)
        with self.assertRaisesRegex(ValueError, "identity"):
            client.cancel(result, row=dict(remote.read(), id=46))
        with self.assertRaisesRegex(ValueError, "completed update"):
            client.cancel(result, row=dict(remote.read(), title="Agent title", body="Agent body"))
        self.assert_pending(client, result)
        client.cancel(result, row=remote.read())
        self.assertFalse(client.call("status")["reconciliation"])
        ledger.execute(client.repo, "move", dict(storyIds=[sid], column="in_progress"),
                       ledger.load(client.repo)[1])

    def test_definite_conflict_should_allow_cancel_and_reconcile(self):
        remote, client = FakeProvider(True), self.client()
        sid = client.link()
        result, _ = self.reserve(client, sid, remote, "update")
        remote.human_edit(body="Human requirement")
        with self.assertRaises(PreconditionFailed):
            remote.write(result["action"])
        client.cancel(result, row=remote.read())
        self.assertEqual(client.pending(), [])
        self.assertEqual(client.apply("pull", row=remote.read())["storyId"], sid)
        self.assertEqual(ledger.load(client.repo)[0]["backlogLinks"][0]["body"], "Human requirement")
        self.assertEqual(remote.writes, [])

    def test_reverted_requirements_use_current_snapshot_and_preserve_frozen_story(self):
        remote, client = FakeProvider(True), self.client()
        sid = client.link(ready=True)
        result, _ = self.reserve(client, sid, remote, "transition")
        before = ledger.load(client.repo)[0]["stories"]
        remote.human_edit(body="Show gusts")
        with self.assertRaises(PreconditionFailed):
            remote.write(result["action"])
        client.cancel(result, row=remote.read())
        remote.human_edit(body=ROW["body"], state="Human review")
        client.apply("pull", row=remote.read())
        saved, _ = ledger.load(client.repo)
        self.assertFalse(client.call("status")["reconciliation"])
        self.assertEqual(saved["stories"], before)
        link = saved["backlogLinks"][0]
        self.assertEqual((link["revision"], link["state"]), ("v3", "Human review"))

    def test_parallel_independent_ledgers_update_with_and_without_cas(self):
        for conditional in (False, True):
            with self.subTest(conditional=conditional):
                remote, a = FakeProvider(conditional), self.client()
                sid = a.link()
                b = self.clone_client(a)
                left = a.apply("update", storyId=sid, row=remote.read(),
                               title="Agent A", body="A")
                right = b.apply("update", storyId=sid, row=remote.read(),
                                title="Agent B", body="B")
                self.assertTrue(left["dispatch"] and right["dispatch"])
                # Both hosts finish their last reads before either writes.
                self.assertEqual(left["action"]["revision"], right["action"]["revision"])
                first = remote.write(left["action"])
                self.assert_verified(a, left, first)
                if conditional:
                    with self.assertRaises(PreconditionFailed):
                        remote.write(right["action"])
                    self.assertEqual(remote.read()["body"], "A")
                    self.assert_pending(b, right)
                    self.assertEqual(len(remote.writes), 1)
                else:
                    second = remote.write(right["action"])
                    self.assert_verified(b, right, second)
                    self.assertEqual(remote.read()["body"], "B")
                    self.assertEqual(len(remote.writes), 2)
                    # A's receipt is historical, not proof of current content.
                    self.assertTrue(a.verify(left, first)["replay"])
                    with self.assertRaisesRegex(ValueError, "earlier observation"):
                        a.verify(left, remote.read())

    def test_parallel_independent_ledgers_comment_marker_search_is_not_atomic(self):
        for conditional, covers_comments, expected_count in (
                (False, True, 2), (True, True, 1), (True, False, 2)):
            with self.subTest(conditional=conditional, covers_comments=covers_comments):
                remote = FakeProvider(conditional, comment_changes_revision=covers_comments)
                a = self.client()
                sid = a.link()
                b = self.clone_client(a)
                left, _ = self.reserve(a, sid, remote, "comment")
                right, _ = self.reserve(b, sid, remote, "comment")
                marker = left["action"]["marker"]
                self.assertEqual(marker, right["action"]["marker"])
                # Both complete marker searches before either posts.
                self.assertFalse(any(marker in c for c in remote.comments()))
                self.assertFalse(any(marker in c for c in remote.comments()))
                remote.write(left["action"])
                if expected_count == 1:
                    with self.assertRaises(PreconditionFailed):
                        remote.write(right["action"])
                    # Exact existing comment is a valid desired-effect readback.
                    self.assert_verified(a, left, remote.read(), comments=remote.comments())
                    self.assert_verified(b, right, remote.read(), comments=remote.comments())
                else:
                    remote.write(right["action"])
                    for client, result in ((a, left), (b, right)):
                        with self.assertRaisesRegex(ValueError, "one exact comment"):
                            client.verify(result, remote.read(), comments=remote.comments())
                        self.assert_pending(client, result)
                self.assertEqual(sum(marker in c for c in remote.comments()), expected_count)

    def test_parallel_creation_marker_search_has_no_atomic_uniqueness(self):
        for conditional in (False, True):
            with self.subTest(conditional=conditional):
                remote, a = FakeProvider(conditional), self.client()
                a.link()
                sid = a.new_story()
                b = self.clone_client(a)
                left, _ = self.reserve(a, sid, remote, "create")
                right, _ = self.reserve(b, sid, remote, "create")
                marker = left["action"]["marker"]
                self.assertEqual(marker, right["action"]["marker"])
                # Even complete searches cannot serialize two creations.
                self.assertFalse(any(marker in r["body"] for r in remote.list_rows()))
                self.assertFalse(any(marker in r["body"] for r in remote.list_rows()))
                row_a, row_b = remote.write(left["action"]), remote.write(right["action"])
                self.assertNotEqual(row_a["id"], row_b["id"])
                self.assertEqual(sum(marker in r["body"] for r in remote.list_rows()), 2)
                # The helper only sees one row per verification. A correct
                # host must stop rather than decide which duplicate is right.
                self.assert_pending(a, left)
                self.assert_pending(b, right)

    def test_committed_write_lost_response_recovers_without_replay(self):
        for conditional in (False, True):
            for op in ("create", "update", "transition", "comment"):
                with self.subTest(conditional=conditional, op=op):
                    remote, client = FakeProvider(conditional), self.client()
                    sid = client.link(ready=(op == "transition"))
                    if op == "create":
                        sid = client.new_story()
                    result, args = self.reserve(client, sid, remote, op)
                    with self.assertRaises(ResponseLost):
                        remote.write(result["action"], lose_response=True)
                    self.assert_pending(client, result)
                    # Even a new host using the same ledger cannot redispatch.
                    resumed = Client(client.repo)
                    duplicate = resumed.apply(op, **args)
                    self.assertFalse(duplicate["dispatch"])
                    self.assertIsNone(duplicate["action"])
                    self.assertEqual(duplicate["operationId"], result["operationId"])
                    if op == "create":
                        matches = [r for r in remote.list_rows()
                                   if result["action"]["marker"] in r["body"]]
                        self.assertEqual(len(matches), 1)
                        row, details = matches[0], {}
                    else:
                        row = remote.read()
                        details = {"comments": remote.comments()} if op == "comment" else {}
                    self.assert_verified(resumed, result, row, **details)
                    self.assertTrue(resumed.verify(result, row, **details)["replay"])
                    self.assertEqual(len(remote.writes), 1)

    def test_definite_nonwrite_with_unchanged_revision_can_cancel(self):
        for conditional in (False, True):
            for op in ("create", "update", "transition", "comment"):
                with self.subTest(conditional=conditional, op=op):
                    remote, client = FakeProvider(conditional), self.client()
                    sid = client.link(ready=(op in ("update", "transition")))
                    if op == "create":
                        sid = client.new_story()
                    result, _ = self.reserve(client, sid, remote, op)
                    # A definitive transport rejection is modeled by not
                    # invoking the write. A timeout alone is not this evidence.
                    if op == "create":
                        evidence = dict(rows=remote.list_rows(), complete=True)
                    else:
                        evidence = dict(row=remote.read())
                        if op == "comment":
                            evidence.update(comments=remote.comments(), complete=True)
                    self.assertEqual(client.cancel(result, **evidence)["cancelled"],
                                     result["operationId"])
                    self.assertEqual(client.pending(), [])
                    self.assertEqual(remote.writes, [])
                    if op == "update":
                        ledger.execute(client.repo, "move",
                                       dict(storyIds=[sid], column="in_progress"),
                                       ledger.load(client.repo)[1])

    def test_cancel_rejects_wrong_identity_and_visible_write(self):
        remote, client = FakeProvider(True), self.client()
        sid = client.link()
        result, _ = self.reserve(client, sid, remote, "update")
        with self.assertRaisesRegex(ValueError, "identity"):
            client.cancel(result, row=dict(remote.read(), id=99))
        # The host must not claim non-application when the intended content
        # is already visible. Keep the existing safety check in any fix.
        with self.assertRaisesRegex(ValueError, "Verify the completed update"):
            client.cancel(result, row=dict(remote.read(), title="Agent title",
                                           body="Agent body"))
        self.assert_pending(client, result)

    def test_lost_response_then_human_state_change_survives_content_verification(self):
        for conditional in (False, True):
            with self.subTest(conditional=conditional):
                remote, client = FakeProvider(conditional), self.client()
                sid = client.link()
                result, _ = self.reserve(client, sid, remote, "update")
                with self.assertRaises(ResponseLost):
                    remote.write(result["action"], lose_response=True)
                remote.human_edit(state="Human review")
                self.assert_verified(client, result, remote.read())
                self.assertEqual(remote.read()["state"], "Human review")
                self.assertEqual(len(remote.writes), 1)

    def test_unknown_timeout_without_commit_must_remain_pending(self):
        for conditional in (False, True):
            with self.subTest(conditional=conditional):
                remote, client = FakeProvider(conditional), self.client()
                sid = client.link()
                result, args = self.reserve(client, sid, remote, "update")
                # No mutation is visible, but host has no definite non-write evidence.
                with self.assertRaisesRegex(ValueError, "Remote content not confirmed"):
                    client.verify(result, remote.read())
                with self.assertRaisesRegex(ValueError, "definite non-write"):
                    client.call("cancel", operationId=result["operationId"],
                                notApplied=False, reason="Timeout", row=remote.read())
                self.assertFalse(client.apply("update", **args)["dispatch"])
                self.assert_pending(client, result)
                self.assertEqual(remote.writes, [])

    def test_lost_response_then_human_changes_written_field_is_unresolved(self):
        for conditional in (False, True):
            with self.subTest(conditional=conditional):
                remote, client = FakeProvider(conditional), self.client()
                sid = client.link()
                result, args = self.reserve(client, sid, remote, "update")
                with self.assertRaises(ResponseLost):
                    remote.write(result["action"], lose_response=True)
                remote.human_edit(body="New human requirement")
                with self.assertRaisesRegex(ValueError, "Remote content not confirmed"):
                    client.verify(result, remote.read())
                self.assertFalse(client.apply("update", **args)["dispatch"])
                self.assert_pending(client, result)
                self.assertEqual(remote.read()["body"], "New human requirement")
                self.assertEqual(len(remote.writes), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
