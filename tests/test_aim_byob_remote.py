"""Offline checks of the BYOB wire formats, access boundaries and retries."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import aim_byob_remote as remote

REPO = "example/shop"
ISSUE = dict(id=9723, number=12, title="Cart", body=None, updated_at="v2",
             state="open", html_url=f"https://github.com/{REPO}/issues/12",
             labels=[{"name": "bug"}])
SOURCE = "aBcd0123"
FIRST, LAST, CARD_ID = "1" * 24, "2" * 24, "3" * 24
BOARD = dict(id="4" * 24, shortLink=SOURCE, closed=False,
             lists=[dict(id=FIRST, name="Todo"), dict(id=LAST, name="Done")])
CARD = dict(id=CARD_ID, name="Cart", desc="Resume", idBoard=BOARD["id"],
            idList=FIRST, closed=False, dateLastActivity="v1", url="https://trello.com/c/xYz12345/cart")
GH_EXPECTED = dict(uid="9723", revision="v2", state="open", title="Cart", body="")
TR_EXPECTED = dict(uid=CARD_ID, revision="v1", state=FIRST, title="Cart", body="Resume")
BODY = "Reviewed\n\n[AIM:" + "a" * 64 + "]"


def gh_result(data):
    return subprocess.CompletedProcess([], 0, stdout=json.dumps(data).encode())


class TransportTests(unittest.TestCase):
    @patch("aim_byob_remote.subprocess.run")
    def test_issue_pages_omit_pulls_and_preserve_distinct_ids(self, run):
        run.return_value = gh_result([[dict(ISSUE, pull_request={})], [ISSUE]])
        self.assertEqual(remote.list_items("github", REPO), [
            dict(provider="github", source=REPO, key="12", uid="9723", title="Cart",
                 body="", revision="v2", state="open", labels=["bug"], url=ISSUE["html_url"])])
        command = run.call_args.args[0]
        self.assertIn("--paginate", command)
        self.assertIn("--slurp", command)
        self.assertIn("github.com", command)
        self.assertIn("state=open", " ".join(command))

    @patch("aim_byob_remote._trello")
    def test_get_card_and_move_only_on_this_board(self, api):
        api.side_effect = [BOARD, CARD, BOARD, CARD, dict(CARD, idList=LAST, dateLastActivity="v2")]
        item = remote.get_item("trello", SOURCE, CARD_ID)
        self.assertEqual(item, dict(provider="trello", source=SOURCE, key=CARD_ID, uid=CARD_ID,
                                    title="Cart", body="Resume", revision="v1", state=FIRST,
                                    url=CARD["url"], lists={FIRST: "Todo", LAST: "Done"}))
        result = remote.apply_action(dict(provider="trello", op="move", source=SOURCE,
                                          key=CARD_ID, state=LAST), expected=TR_EXPECTED)
        self.assertEqual(api.call_args.args, (f"cards/{CARD_ID}", "PUT", {"idList": LAST}))
        self.assertEqual((result["revision"], result["state"]), ("v2", LAST))

    @patch("aim_byob_remote._trello")
    def test_paginated_trello_cards(self, api):
        page = [dict(CARD, id=f"{n:024x}") for n in range(1001, 1, -1)]
        api.side_effect = [BOARD, page, [CARD, dict(CARD, closed=True)]]
        items = remote.list_items("trello", SOURCE)
        self.assertEqual(len(items), 1001)
        self.assertEqual(items[-1]["key"], CARD_ID)
        self.assertIn("&before=" + page[-1]["id"], api.call_args.args[0])

    @patch("aim_byob_remote._trello")
    def test_trello_create_move_outside_board_and_archived(self, api):
        action = dict(provider="trello", op="create", title="Cart", body=BODY, source=SOURCE, state=FIRST)
        api.side_effect = [BOARD, [], dict(CARD, desc=BODY)]
        self.assertEqual(remote.apply_action(action)["key"], CARD_ID)
        self.assertEqual(api.call_args.args, ("cards", "POST", dict(name="Cart", desc=BODY, idList=FIRST)))
        api.side_effect = [BOARD, [dict(CARD, desc=BODY, closed=True)]]
        with self.assertRaisesRegex(ValueError, "archived"):
            remote.apply_action(action)
        self.assertIn("/cards/all?", api.call_args.args[0])
        for card in (CARD, dict(CARD, idBoard="9" * 24), dict(CARD, id="8" * 24)):
            api.side_effect = [BOARD, card]
            with self.assertRaises(ValueError):
                remote.apply_action(dict(action, key=CARD_ID, state="7" * 24, op="move"), expected=TR_EXPECTED)
            self.assertEqual(api.call_args.args, ("cards/" + CARD_ID,))

    @patch("aim_byob_remote._trello")
    def test_trello_checks_all_comments_before_retry(self, api):
        action = dict(provider="trello", op="comment", body=BODY, source=SOURCE, key=CARD_ID)
        done = dict(data=dict(text=BODY))
        older = [dict(data=dict(text="Other"), id=f"{n:024x}") for n in range(1001, 1, -1)]
        api.side_effect = [BOARD, CARD, [], done]
        self.assertEqual(remote.apply_action(action, expected=TR_EXPECTED), dict(commented=True))
        self.assertEqual(api.call_args.args, ("cards/" + CARD_ID + "/actions/comments", "POST", dict(text=BODY)))
        api.side_effect = [BOARD, CARD, older, [done]]
        self.assertEqual(remote.apply_action(action, expected=TR_EXPECTED), dict(commented=False))
        self.assertIn("&before=", api.call_args.args[0])

    @patch("aim_byob_remote.subprocess.run")
    def test_github_close_and_reject_pull_and_redirect(self, run):
        action = dict(provider="github", op="close", source=REPO, key="12")
        run.side_effect = [gh_result(ISSUE), gh_result(dict(ISSUE, state="closed"))]
        self.assertEqual(remote.apply_action(action, expected=GH_EXPECTED)["state"], "closed")
        self.assertIn("PATCH", run.call_args.args[0])
        self.assertEqual(json.loads(run.call_args.kwargs["input"]), {"state": "closed"})
        for row in (dict(ISSUE, pull_request={}),
                    dict(ISSUE, html_url="https://github.com/other/shop/issues/12")):
            run.side_effect = [gh_result(row)]
            with self.assertRaises(ValueError):
                remote.apply_action(action, expected=GH_EXPECTED)
            self.assertIn("GET", run.call_args.args[0])

    @patch("aim_byob_remote.subprocess.run")
    def test_github_comment_no_shell_interpolation_and_reconcile(self, run):
        body = "@filename\n" + BODY
        action = dict(provider="github", source=REPO, op="comment", key="12", body=body)
        run.side_effect = [gh_result(ISSUE), gh_result([[]]), gh_result(dict(body=body))]
        self.assertTrue(remote.apply_action(action, expected=GH_EXPECTED)["commented"])
        self.assertNotIn(body, str(run.call_args.args))
        self.assertEqual(json.loads(run.call_args.kwargs["input"]), {"body": body})
        run.side_effect = [gh_result(ISSUE), gh_result([[], [dict(body=body)]])]
        self.assertFalse(remote.apply_action(action, expected=GH_EXPECTED)["commented"])
        self.assertIn("GET", run.call_args.args[0])

    @patch("aim_byob_remote.subprocess.run")
    def test_create_recovers_closed_issue_and_rejects_marker_collisions(self, run):
        action = dict(provider="github", source=REPO, op="create", title="Cart", body=BODY)
        issue = dict(ISSUE, body=BODY)
        run.side_effect = [gh_result([[]]), gh_result(dict(full_name=REPO)), gh_result(issue)]
        self.assertEqual(remote.apply_action(action)["uid"], "9723")
        self.assertEqual(json.loads(run.call_args.kwargs["input"]), {"body": BODY, "title": "Cart"})
        run.side_effect = [gh_result([[dict(issue, state="closed")]])]
        self.assertEqual(remote.apply_action(action)["state"], "closed")
        self.assertIn("state=all", " ".join(run.call_args.args[0]))
        for matches in ([issue, issue], [dict(issue, title="Changed")], [dict(issue, body="Other " + BODY)]):
            run.side_effect = [gh_result([matches])]
            with self.assertRaises(ValueError):
                remote.apply_action(action)
            self.assertIn("GET", run.call_args.args[0])

    @patch("aim_byob_remote._github")
    @patch("aim_byob_remote._trello")
    def test_invalid_targets_never_reach_transport(self, trello, github):
        for p, s, key in [("github", "org/..", "12"), ("github", REPO, "12/comments"),
                          ("github", "org/repo#frag", "12"), ("trello", "a?cmd=12", CARD_ID),
                          ("trello", SOURCE, "untrusted"), ("other", REPO, "12")]:
            with self.assertRaises(ValueError):
                remote.get_item(p, s, key)
        trello.assert_not_called()
        github.assert_not_called()

    @patch.dict(os.environ, {"TRELLO_API_KEY": "apikey", "TRELLO_TOKEN": "secret"})
    @patch("aim_byob_remote.request.build_opener")
    def test_trello_credentials_only_in_header_and_no_redirects(self, build):
        build.return_value.open.side_effect = HTTPError("url", 302, "secret", {}, None)
        with self.assertRaisesRegex(ValueError, "Trello request failed") as failure:
            remote.list_items("trello", SOURCE)
        self.assertNotIn("secret", str(failure.exception))
        req = build.return_value.open.call_args.args[0]
        self.assertTrue(req.full_url.startswith("https://api.trello.com/1/boards/" + SOURCE + "?"))
        self.assertNotIn("secret", req.full_url)
        self.assertEqual(req.get_header("Authorization"), 'OAuth oauth_consumer_key="apikey", oauth_token="secret"')
        self.assertIsNone(build.call_args.args[0].redirect_request(req, None, 302, "", {}, "https://example.org"))

    @patch("aim_byob_remote.subprocess.run")
    def test_incomplete_or_failed_reads_never_trigger_create(self, run):
        action = dict(provider="github", source=REPO, op="create", title="Cart", body=BODY)
        for out in (gh_result([]), gh_result([[], None]), subprocess.TimeoutExpired("secret", 60)):
            run.side_effect = [out]
            with self.assertRaises(ValueError) as failure:
                remote.apply_action(action)
            self.assertNotIn("secret", str(failure.exception))
            self.assertIn("GET", run.call_args.args[0])

    @patch("aim_byob_remote.subprocess.run")
    def test_recheck_expectation_before_remote_change(self, run):
        action = dict(provider="github", op="close", source=REPO, key="12")
        for expected in [None] + [dict(GH_EXPECTED, **{k: "edited"}) for k in GH_EXPECTED]:
            run.side_effect = [gh_result(ISSUE)]
            with self.assertRaisesRegex(ValueError, "Stale"):
                remote.apply_action(action, expected=expected)
            self.assertIn("GET", run.call_args.args[0])

    @patch("aim_byob_remote.subprocess.run")
    def test_create_checks_target_after_empty_listing(self, run):
        action = dict(provider="github", source=REPO, op="create", title="Cart", body=BODY)
        run.side_effect = [gh_result([[]]), gh_result(dict(full_name="different/repo"))]
        with self.assertRaisesRegex(ValueError, "repository"):
            remote.apply_action(action)
        self.assertIn("GET", run.call_args.args[0])
