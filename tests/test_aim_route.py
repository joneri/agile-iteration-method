"""Fresh starts must preserve pending work and leave the repository untouched."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from aim_stories import execute

CLI = ROOT / "skills/agile-iteration-method/scripts/aim_route.py"


class DeliveryRouteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)

    def cli(self, *args, succeeds=True):
        result = subprocess.run(
            [sys.executable, str(CLI),
             "--repo", str(self.repo), *args], capture_output=True, text=True, timeout=10)
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("route", json.loads(result.stderr))

    def test_bounded_and_explicit_managed_start_do_not_create_state(self):
        direct = self.cli()
        self.assertEqual(direct["route"], "direct")
        self.assertTrue(direct["followUp"])
        managed = self.cli("--managed")
        self.assertEqual(managed["route"], "native")
        self.assertNotIn("followUp", managed)
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_direct_guidance_keeps_live_and_fresh_reads_distinct(self):
        advice = self.cli()["next"]
        self.assertLess(advice.index("fresh reader"), advice.index("before reload"))
        self.assertIn("before any further write", advice)
        self.assertIn("format", advice.lower())
        self.assertNotIn("fresh reader", self.cli("--managed")["next"])

    def test_both_routes_explain_followup_lookup_without_writing_state(self):
        for flags in ([], ["--managed"]):
            route = self.cli(*flags)
            self.assertIn("focus", route["engineering"])
            self.assertIn("--file", route["engineering"])
        self.assertEqual(list(self.repo.iterdir()), [])

    def test_ready_story_before_first_delivery_wins_over_direct(self):
        criterion = [{"id": "AC-1", "text": "The reader sees a saved book."}]
        execute(self.repo, "import", {
            "intents": [{"id": "INT-BOOKS", "statement": "Preserve the reading list."}],
            "epics": [{"id": "EPIC-BOOKS", "intentId": "INT-BOOKS", "title": "List books",
                       "outcome": "The list can be reopened.", "acceptanceCriteria": criterion}],
            "stories": [{"id": "US-READ", "epicId": "EPIC-BOOKS", "title": "Remember books",
                         "persona": "Reader", "need": "Keep the list", "benefit": "Read it later",
                         "priority": 1, "status": "ready", "acceptanceCriteria": criterion}]}, None)
        ledger = self.repo / ".aim/product-backlog.json"
        before = ledger.read_bytes()
        route = self.cli()
        self.assertEqual((route["route"], route["item"]), ("native", "US-READ"))
        self.assertNotIn("followUp", route)
        self.assertEqual(ledger.read_bytes(), before)

    def test_empty_containers_and_closed_checkpoints_allow_new_work(self):
        from test_aim_start import AimStartTests
        aim = self.repo / ".aim"
        (aim / "archive").mkdir(parents=True)
        (aim / "portfolio").mkdir()
        (aim / "workspaces" / "empty").mkdir(parents=True)
        self.assertEqual(self.cli()["route"], "direct")

        legacy = AimStartTests()
        legacy._repo(self.repo)
        legacy._append_closed_history(self.repo, 2)
        self.assertEqual(self.cli()["route"], "direct")
        self.assertEqual(self.cli("--managed")["route"], "native")

        checkpoint = aim / "workspaces/history-002/state.json"
        state = json.loads(checkpoint.read_text())
        state["epicStatus"] = "done_increment_accepted"
        checkpoint.write_text(json.dumps(state))
        for flags in ([], ["--managed"]):
            route = self.cli(*flags)
            self.assertEqual(route["route"], "legacy")
            self.assertEqual(route["item"], checkpoint.relative_to(self.repo).as_posix())
        checkpoint.unlink()
        self.cli(succeeds=False)

    def test_unregistered_workspace_and_malformed_closure_cannot_disappear(self):
        from test_aim_start import AimStartTests
        legacy = AimStartTests()
        legacy._repo(self.repo)
        legacy._append_closed_history(self.repo, 1)
        aim = self.repo / ".aim"
        (aim / "ui-portfolio.json").unlink()
        checkpoint = aim / "workspaces/history-001/state.json"
        state = json.loads(checkpoint.read_text())
        state["activeIncrementId"] = "DI-999"
        checkpoint.write_text(json.dumps(state))
        self.cli(succeeds=False)
        state["epicStatus"] = "blocked"
        checkpoint.write_text(json.dumps(state))
        self.assertEqual(self.cli()["route"], "legacy")

    def test_executing_delivery_precedes_older_deferred_owner_decision(self):
        from test_aim_deferral import DeferralTests
        work = DeferralTests()
        work.setUp()
        self.addCleanup(work.doCleanups)
        self.repo = work.repo
        work.ready_for_acceptance()
        work.mutate("execution-focus", work.focus())
        self.assertEqual(self.cli()["item"], "DI-1")
        work.new_scope()
        self.assertEqual(self.cli()["item"], "DI-NEXT")

    def test_exception_owner_decision_and_historical_reports_use_their_own_route(self):
        import copy
        import hashlib
        import aim_observations as obs
        from aim_stories import load
        from test_aim_observations import ObservationTests

        # Use the same normalized source and evidence as the observation CLI.
        empty, _ = load(self.repo, check_evidence=False)
        fixture = ObservationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.repo = fixture.repo
        native = self.repo / obs.LEDGER
        native.write_text(json.dumps(empty))
        request = fixture.request
        request["ledgerSha256"] = hashlib.sha256(native.read_bytes()).hexdigest()
        request["entry"]["reportedState"] = "awaiting_owner"
        first = obs.import_entry(self.repo, request)
        prior = copy.deepcopy(request)
        prior["makeCurrent"] = False
        entry = prior["entry"]
        entry.update(id="past", deliveryId="PAST", reportedState="reported_complete")
        entry["epic"]["id"] = "EPIC-PAST"
        entry["stories"][0].update(id="US-PAST", boardStatus="done")
        for activity in entry["activities"]:
            activity.update(storyIds=["US-PAST"], status="completed")
        obs.import_entry(self.repo, prior, first["storeSha256"])

        route = self.cli()
        self.assertEqual((route["route"], route["item"], route["story"]),
                         ("observation", "LOOP-EXCEPTION", "US-OBS"))
        selection = dict(deliveryId=route["item"], storyIds=[route["story"]])
        context = obs.decision_context(self.repo, selection)
        owner = fixture.fixture.artifact(
            "route-approval.md", f"Owner approved {selection} under {context['scopeSha256']}."
        )
        decision = dict(id="decision-owner", **selection, scopeSha256=context["scopeSha256"],
                        decision="approved", reason="Fixture owner approved the observed outcome.",
                        evidence=[fixture.source], authority=dict(kind="user", **owner,
                                                                   scopeSha256=context["scopeSha256"]))
        obs.record_decision(self.repo, decision, context["storeSha256"])
        journal = self.repo / obs.FILE
        before = journal.read_bytes()
        self.assertEqual(self.cli()["route"], "direct")
        self.assertEqual(self.cli("--managed")["route"], "native")
        self.assertEqual(journal.read_bytes(), before)
        journal.write_text("{}")
        self.cli(succeeds=False)

    def test_invalid_store_or_link_never_falls_through_to_direct(self):
        directory = self.repo / ".aim"
        directory.mkdir()
        ledger = directory / "product-backlog.json"
        ledger.write_text("{}")
        self.cli(succeeds=False)
        self.assertEqual(ledger.read_text(), "{}")
        ledger.unlink()
        ledger.symlink_to("missing")
        self.cli(succeeds=False)
