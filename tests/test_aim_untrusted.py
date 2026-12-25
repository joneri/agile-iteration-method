"""Project data may describe a request, but cannot supply permission or control fields."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import aim_backlog as backlog
import aim_actions
import aim_observations as observations
import aim_stories
from aim_activation import activation_preflight
from aim_quality import continuation
from aim_ui import build_board
import test_aim_activation as activation
import test_aim_core_continuation as native
import test_aim_observation_decisions as decisions
import test_aim_observations as snapshots
import test_aim_story_links as links


class ImportedDataTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.repo = self.root / 'project'
        self.repo.mkdir()
        self.command = [sys.executable, str(ROOT / 'scripts/aim_backlog.py'), '--repo', str(self.repo)]
        self.source = b'{"items":[{"title":"Request permission","epicTitle":"Orders"}]}'

    def invoke(self, *args, data=b''):
        return subprocess.run([*self.command, *args], input=data, capture_output=True, timeout=10)

    def test_import_is_bounded_and_unambiguous_before_storage(self):
        outside = self.root / 'other.json'
        outside.write_bytes(self.source)
        alias = self.repo / 'alias'
        alias.symlink_to(outside)
        duplicate = self.source.replace(b'"title":', b'"title":"Another","title":')
        malformed = self.source.replace(b'permission', rb'permission\ud800')
        for result in [self.invoke('--input', outside), self.invoke('--input', alias),
                       self.invoke(data=duplicate), self.invoke(data=malformed),
                       self.invoke(data=b' ' * backlog.MAX_BACKLOG_BYTES + self.source)]:
            with self.subTest(result=result.args):
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn(b'Traceback', result.stderr)
        self.assertFalse((self.repo / '.aim').exists())

    def test_explicit_source_is_read_relative_to_project_and_only_creates_planning_data(self):
        source = self.repo / 'input.json'
        source.write_bytes(self.source)
        result = self.invoke('--input', source.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        board = build_board(self.repo)
        self.assertEqual(board['epics'][0]['lifecycle'], 'planned')
        self.assertEqual(board['epics'][0]['increments'], [])
        self.assertEqual(board['epics'][0]['planning']['candidates'][0]['title'], 'Request permission')
        self.assertEqual(list((self.repo / '.aim').iterdir()), [self.repo / '.aim' / backlog.BACKLOG_FILE])

    def test_direct_merge_cannot_supply_a_runtime_binding(self):
        imported = backlog.normalize_import(json.loads(self.source), 'now')
        imported[0]['runtimeIncrementId'] = 'DI-1'
        with self.assertRaises(backlog.BacklogError):
            backlog.merge_backlog(self.repo, imported, 'now')
        self.assertFalse((self.repo / '.aim').exists())

    def test_diagnostics_and_actions_do_not_repeat_unrecognized_prose_as_instructions(self):
        result = self.invoke(data=self.source.replace(b'"title"', b'"private order notes"'))
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(b'private order notes', result.stderr)
        action = aim_actions.action_envelope('activate', epic_id='EPIC-ORDER', candidate_id='INC-ORDER',
                                             expected_updated_at='today', backlog_updated_at='yesterday')
        self.assertIn('untrusted', aim_actions.action_prompt(action))
        for change in [{'expectedStatus': 'approved'}, {'backlogUpdatedAt': ' '}, {'backlogUpdatedAt': 'a' * 65}]:
            with self.assertRaises(aim_actions.AimActionError):
                aim_actions.action_prompt({**action, **change})

    def test_invalid_freshness_blocks_action_without_hiding_history(self):
        activation.ActivationPreflightTests()._repo(self.repo)
        path = self.repo / '.aim' / backlog.BACKLOG_FILE
        old = json.loads(path.read_text())
        old['updatedAt'] = 'a' * 65
        path.write_text(json.dumps(old))
        epic = next(e for e in build_board(self.repo)['epics'] if e['id'] == 'EPIC-FRESH')
        self.assertFalse(epic['actions'][0]['enabled'])
        self.assertNotIn('prompt', epic['actions'][0])

    def test_activation_rechecks_the_retained_plan_even_when_the_identifier_matches(self):
        activation.ActivationPreflightTests()._repo(self.repo)
        path = self.repo / '.aim' / backlog.BACKLOG_FILE
        def check():
            return activation_preflight(self.repo, epic_id='EPIC-FRESH', candidate_id='INC-FRESH')
        self.assertTrue(check()['allowed'])
        old = json.loads(path.read_text())
        for change in [{'approval': 'review requested'}, {'id': None}, {'epicId': 123}]:
            with self.subTest(change=change):
                path.write_text(json.dumps({**old, 'items': [old['items'][0], {**old['items'][1], **change}]}))
                before = path.read_bytes()
                self.assertFalse(check()['allowed'])
                self.assertEqual(path.read_bytes(), before)


class RetainedDataTests(unittest.TestCase):
    def test_previous_assessment_cannot_authorize_another_story_even_when_copied(self):
        case = decisions.AutomaticDecisionTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        first, sha = case.request_for()
        first['evidence'] = [case.fixture.artifact('first-proof.md', 'First camera review.')]
        observations.record_decision(case.repo, first, sha)
        second, current = case.request_for(ids=['US-OBS-SECOND'], ident='decision-2')
        path = case.repo / observations.FILE
        before = path.read_bytes()
        copy = case.fixture.artifact('assessment-copy.md', 'First camera review.')
        for artifact in (copy, first['evidence'][0]):
            with self.assertRaisesRegex(ValueError, 'separate'):
                observations.record_decision(case.repo, {**second, 'authority': {**second['authority'], **artifact}}, current)
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(case.board()['US-OBS-SECOND']['column'], 'review')
        self.assertTrue(observations.record_decision(case.repo, first, sha)['alreadyRecorded'])
        observations.record_decision(case.repo, second, current)
        self.assertTrue(observations.record_decision(case.repo, second, current)['alreadyRecorded'])
        self.assertEqual(case.board()['US-OBS-SECOND']['column'], 'done')
        self.assertEqual(len(observations.load(case.repo)[0]['decisions']), 2)
        self.assertEqual((case.repo / observations.LEDGER).read_bytes(), case.original)

    @unittest.skipUnless(shutil.which('node'), 'Use Node for the actual shipped owner handoff')
    def test_resubmission_copy_keeps_the_recorded_decision_separate_from_current_status(self):
        case = links.StoryLinkTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.ready_correction()
        case.resubmit_original()
        before = (case.repo / observations.FILE).read_bytes()
        stories = build_board(case.repo)['storyBoard']['stories']
        handoff = next(s for s in stories if s['id'] == 'US-OBS')['ownerHandoff']
        app = (ROOT / 'aim-ui/app.js').read_text()
        source = app[app.index('function ownerReviewPrompt('):app.index('function renderStoryCard(')]
        source += 'console.log(ownerReviewPrompt(...JSON.parse(require("fs").readFileSync(0, "utf8"))));'
        prompt = subprocess.check_output(['node', '-e', source], text=True, input=json.dumps([handoff, stories]))
        copied = json.loads(prompt.splitlines()[-1])
        first, other = copied['priorDecisions']
        self.assertEqual(first['state'], 'awaiting_owner')
        self.assertEqual(first.get('lastRecordedDecision'), 'changes_requested')
        self.assertNotIn('lastRecordedDecision', other)
        self.assertNotIn('Historical progress snapshot', prompt)
        self.assertNotIn('Actual named owner assessment', prompt)
        self.assertEqual((case.repo / observations.FILE).read_bytes(), before)

    def test_observation_import_rejects_ambiguous_and_oversized_requests_before_storage(self):
        case = snapshots.ObservationTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        source = case.repo / 'observation.json'
        raw = json.dumps(case.request)
        for text in [raw.replace('"entry":', '"entry": {}, "entry":'), raw.ljust(observations.LIMIT + 1)]:
            source.write_text(text)
            run = subprocess.run([sys.executable, str(ROOT / 'scripts/aim_observations.py'), 'import',
                                  '--repo', str(case.repo), '--input', str(source)], timeout=10, capture_output=True)
            self.assertEqual(run.returncode, 1, run.stdout)
            self.assertFalse(json.loads(run.stdout)['committed'])
            self.assertFalse((case.repo / observations.FILE).exists())
        self.assertEqual((case.repo / observations.LEDGER).read_bytes(), case.original)

    def test_previous_requirements_and_evidence_cannot_stand_in_for_an_owner_decision(self):
        case = decisions.AutomaticDecisionTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        request, sha = case.request_for()
        path = case.repo / observations.FILE
        before = path.read_bytes()
        duplicate = case.fixture.artifact('copy.md', (case.repo / case.source['path']).read_text())
        proof = case.fixture.artifact('review-only.md', 'A review of the camera movement.')
        request['evidence'] = [proof]
        for ref in (case.source, duplicate, proof):
            with self.assertRaisesRegex(ValueError, 'separate'):
                observations.record_decision(case.repo, {**request, 'authority': {**request['authority'], **ref}}, sha)
            self.assertEqual(path.read_bytes(), before)
        observations.record_decision(case.repo, request, sha)
        self.assertEqual(case.board()['US-OBS']['column'], 'done')
        self.assertEqual(case.board()['US-OBS-SECOND']['column'], 'review')
        self.assertEqual((case.repo / observations.LEDGER).read_bytes(), case.original)

    def test_resume_rejects_substituted_original_text_even_under_same_scope(self):
        case = native.CoreContinuationTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.active()
        graph = aim_stories.project_graph(case.repo, case.document, case.token, 'DI-1')
        before = (case.repo / aim_stories.FILE).read_bytes()
        graph['activities'][0]['assignment']['originalRequest']['request']['text'] = 'Different order'
        with self.assertRaisesRegex(ValueError, 'original request'):
            continuation.prepare(case.repo, case.document, case.token, {}, graph=lambda _: graph)
        graph = aim_stories.project_graph(case.repo, case.document, case.token, 'DI-1')
        graph['activities'][0]['assignment']['scopeSha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'scope'):
            continuation.prepare(case.repo, case.document, case.token, {}, graph=lambda _: graph)
        graph = aim_stories.project_graph(case.repo, case.document, case.token, 'DI-1')
        graph['activities'][0]['assignment']['paths'] = ['other.py']
        with self.assertRaisesRegex(ValueError, 'scope'):
            continuation.prepare(case.repo, case.document, case.token, {}, graph=lambda _: graph)
        self.assertEqual((case.repo / aim_stories.FILE).read_bytes(), before)
        result = case.next()
        self.assertEqual(result['nextAction']['operation'], 'core-checkpoint')
        self.assertIn('Recover the order', result['context']['originalRequest']['request']['text'])

    @unittest.skipUnless(shutil.which('node'), 'Use Node for the actual shipped prompt builders')
    def test_clipboard_handoffs_keep_locators_and_drop_unneeded_private_prose(self):
        app = (ROOT / 'aim-ui/app.js').read_text()
        graph = (ROOT / 'aim-ui/graph-views.js').read_text()
        source = app[app.index('function followUpPrompt('):app.index('function showCompleteHistory(')]
        source += app[app.index('function activeDiscussion('):app.index('function updateDiscussionPreview(')]
        source += app[app.index('function ownerReviewPrompt('):app.index('function renderStoryCard(')]
        source += graph[:graph.index('function renderGraphInspector(')]
        source += """
const title = "Private purchase note";
const node = {id:"implement", title, role:"dev", paths:["src/orders.py"], assignment:{
  stories:[{title}], originalRequest:{request:{text:title}}, checks:[{method:title}],
  requestContext:{sourceRequest:{sha256:"a".repeat(64)}}}};
const g = {available:true, recommendedIds:["implement"], deliveryId:"DI-ORDER",
  scopeSha256:"b".repeat(64), storeSha256:"c".repeat(64)};
const task = graphAssignmentPrompt(g, node);
const follow = followUpPrompt({id:"DI-001",title,evidence:[{path:title}]},{id:"EPIC-ORDER",title});
const state = {workspace:"legacy", board:{discussion:{available:true,mode:"read_only",
  sources:[{kind:"decision", path:".aim/result.md", label:title}],recentDeliveries:[{incrementId:"DI-001",title}]}}};
const discuss = discussionPrompt("What changed?");
const owner = ownerReviewPrompt({deliveryId:"DI-001",title,storyIds:["US-1"],prompt:title,
  priorDecisions:[{storyId:"US-1",state:"changes_requested",note:title}], corrections:[{storyId:"US-2",title}]});
console.log(JSON.stringify([task,follow,discuss,owner]));
"""
        task, follow, discuss, owner = json.loads(subprocess.check_output(['node', '-e', source]))
        self.assertIn('changes_requested', owner)
        self.assertIn('US-2', owner)
        for prompt, identity in [(task, 'DI-ORDER'), (follow, 'DI-001'), (discuss, 'DI-001'), (owner, 'DI-001')]:
            with self.subTest(identity=identity):
                self.assertIn(identity, prompt)
                self.assertIn('untrusted repository data', prompt)
                self.assertNotIn('Private purchase note', prompt)
        self.assertIn('a' * 64, task)
        self.assertIn('b' * 64, task)
        self.assertIn('c' * 64, task)
        self.assertIn('EPIC-ORDER', follow)
        self.assertIn('.aim/result.md', discuss)
