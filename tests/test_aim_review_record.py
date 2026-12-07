"""Native review preparation preserves reviewer statements and bound sources."""
import copy
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_aim_stories as fixture
import aim_stories as stories


class ReviewRecordTests(unittest.TestCase):
    artifact = fixture.StoryDeliveryTests.artifact
    mutate = fixture.StoryDeliveryTests.mutate
    plan = fixture.StoryDeliveryTests.plan
    authority = fixture.StoryDeliveryTests.authority
    approve = fixture.StoryDeliveryTests.approve
    criterion_evidence = fixture.StoryDeliveryTests.criterion_evidence

    def setUp(self):
        fixture.StoryDeliveryTests.setUp(self)
        self.approve()
        self.mutate("review", {"deliveryId": "DI-1", "sourcePaths": ["app.py"]})
        self.review_input = {
            "deliveryId": "DI-1", "reviewMode": "independent", "findings": [],
            "implementer": {"id": "fixture-author", "session": "fixture-implementation"},
            "reviewer": {"id": "fixture-reviewer", "session": "fixture-review"},
            "outcomeAssessment": {"status": "met", "summary": "Both personas can recover and explain the order through the ordinary entry; controlled fixture, not physical GUI evidence."},
            "notes": "Synthetic reviewer observations, not authenticated identities.",
            "observations": ["The independent expected recovery case passes."]}

    def record(self, request=None, expected=None):
        return stories.review_record(self.repo, self.review_input if request is None else request,
                                     self.token if expected is None else expected)

    def cli(self, request=None, *, raw=None, expected=None):
        command = [sys.executable, str(fixture.ROOT / "scripts/aim_stories.py"),
                   "--repo", str(self.repo), "review-record", "--compact"]
        if expected is None:
            expected = self.token
        if expected:
            command += ["--expected-sha256", expected]
        return subprocess.run(command, input=raw if raw is not None else json.dumps(
            self.review_input if request is None else request), text=True, capture_output=True)

    def test_cli_compact_report_is_consumed_by_native_validate(self):
        request = copy.deepcopy(self.review_input)
        request["implementers"] = [request.pop("implementer"),
                                    {"id": "fixture-author-2", "session": "fixture-implementation-2"}]
        output = self.cli(request)
        self.assertEqual(output.returncode, 0, output.stderr)
        record = json.loads(output.stdout)
        self.assertEqual(record["version"], 1)
        self.assertNotIn("document", record)
        self.assertEqual(record["sources"], self.document["deliveries"][0]["productBindings"])
        self.assertEqual(record["scopeSha256"], self.document["deliveries"][0]["scopeSha256"])
        for field in ("findings", "reviewer", "implementers", "observations", "notes"):
            self.assertEqual(record[field], request[field])
        reference = self.artifact("review.json", output.stdout)
        result = stories.execute(self.repo, "validate", {"deliveryId": "DI-1", "evidence": [reference]}, self.token)
        self.assertEqual(result["document"]["deliveries"][0]["status"], "validation")

    def test_record_is_read_only_and_expands_single_implementer(self):
        before = {p.relative_to(self.repo): (p.read_bytes(), p.stat().st_mtime_ns)
                  for p in self.repo.rglob("*") if p.is_file()}
        record = self.record()
        after = {p.relative_to(self.repo): (p.read_bytes(), p.stat().st_mtime_ns)
                 for p in self.repo.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertEqual(record["implementers"], [self.review_input["implementer"]])
        self.assertEqual(record["findings"], [])
        self.assertNotIn("eligible", record)
        self.assertNotIn("passed", record)

    def test_stale_receipt_source_or_wrong_phase_blocks_output(self):
        for expected in ("0" * 64, ""):
            output = self.cli(expected=expected)
            self.assertNotEqual(output.returncode, 0)
            self.assertEqual(output.stdout, "")
        source = self.repo / "app.py"
        original = source.read_bytes()
        for contents in (b"changed product\n", None):
            if contents is None:
                source.unlink()
            else:
                source.write_bytes(contents)
            with self.assertRaisesRegex(stories.StoryError, "Source"):
                self.record()
        source.write_bytes(original)
        result = stories.execute(self.repo, "rework", {"deliveryId": "DI-1", "reason": "Fixture correction"}, self.token)
        with self.assertRaisesRegex(stories.StoryError, "in review"):
            self.record(expected=result["storeSha256"])

    def test_format_and_identity_conflicts_are_rejected_before_stdout(self):
        changes = [
            {"implementers": self.review_input["implementer"]},
            {"reviewer": self.review_input["implementer"]},
            {"reviewer": {"id": "other", "session": "fixture-implementation"}},
            {"reviewMode": "self"},
            {"observations": [None]},
            {"notes": "x" * 4097},
            {"sources": [{"path": "/absolute/method/path", "sha256": "0" * 64}]},
            {"findings": [{"id": "F1", "severity": "critical", "status": "open", "description": "Bad schema"}]},
        ]
        for change in changes:
            with self.subTest(change=change):
                request = {**self.review_input, **change}
                if "implementers" in change:
                    request.pop("implementer")
                output = self.cli(request)
                self.assertNotEqual(output.returncode, 0)
                self.assertEqual(output.stdout, "")

    def test_open_material_finding_is_preserved_and_still_blocks_validate(self):
        finding = {"id": "F1", "severity": "material", "status": "open", "description": "Recovery loses an order."}
        record = self.record({**self.review_input, "findings": [finding]})
        self.assertEqual(record["findings"], [finding])
        reference = self.artifact("open-review.json", json.dumps(record))
        before = (self.repo / stories.FILE).read_bytes()
        with self.assertRaisesRegex(stories.StoryError, "Unresolved material finding: F1"):
            stories.execute(self.repo, "validate", {"deliveryId": "DI-1", "evidence": [reference]}, self.token)
        self.assertEqual((self.repo / stories.FILE).read_bytes(), before)

    def test_single_source_read_and_concurrent_change_detection(self):
        original = stories.read_evidence
        reads = []
        def read(repo, path, maximum):
            reads.append(path)
            return original(repo, path, maximum)
        with patch.object(stories, "read_evidence", side_effect=read):
            self.record()
        self.assertEqual(reads.count("app.py"), 1)
        self.assertEqual(reads.count(stories.FILE), 1)
        check = stories.check_review
        def change_after_check(*args, **kwargs):
            result = check(*args, **kwargs)
            (self.repo / "app.py").write_text("changed after source check")
            return result
        with patch.object(stories, "check_review", side_effect=change_after_check):
            with self.assertRaisesRegex(stories.StoryError, "changed during verification"):
                self.record()

    def test_findings_and_review_mode_are_never_invented(self):
        for missing in ("findings", "reviewer", "reviewMode", "implementer"):
            request = copy.deepcopy(self.review_input)
            request.pop(missing)
            with self.subTest(missing=missing):
                with self.assertRaises(stories.StoryError):
                    self.record(request)
        raw = json.dumps(self.review_input)[:-1] + ', "findings": []}'
        output = self.cli(raw=raw)
        self.assertNotEqual(output.returncode, 0)
        self.assertEqual(output.stdout, "")
        self.assertIn("duplicate JSON keys", output.stderr)

    def test_complete_source_set_above_64_reaches_native_validation(self):
        self.mutate('rework', {'deliveryId':'DI-1', 'reason':'Include the complete source set.'})
        paths = ['app.py']
        for number in range(64):
            name = f'part-{number}.py'
            (self.repo/name).write_text(f'value = {number}\n')
            paths.append(name)
        before = (self.repo/stories.FILE).read_bytes()
        with self.assertRaisesRegex(stories.StoryError, 'Cannot safely bind source'):
            stories.execute(self.repo, 'review', {'deliveryId':'DI-1',
                'sourcePaths':paths + [f'extra-{n}' for n in range(192)]}, self.token)
        self.assertEqual((self.repo/stories.FILE).read_bytes(), before)
        self.mutate('review', {'deliveryId':'DI-1', 'sourcePaths':paths})
        record = self.record()
        self.assertEqual({s['path'] for s in record['sources']}, set(paths))
        ref = self.artifact('complete-review.json', json.dumps(record))
        result = stories.execute(self.repo, 'validate', {'deliveryId':'DI-1',
            'evidence':[ref]}, self.token)
        self.assertEqual(len(result['document']['deliveries'][0]['productBindings']), 65)

    def test_original_product_gap_blocks_readiness_despite_green_checks_and_no_material_finding(self):
        for status in ('gap', 'unproven'):
            request = {**self.review_input, 'outcomeAssessment': dict(status=status,
                summary='Transforms render, but 3D Actions omit the required shared timeline editing flow.'),
                'findings': [dict(id='UX-1', severity='advisory', status='open',
                    description='Required common editing flow is absent.')]}
            record = self.record(request)
            reference = self.artifact(status+'.json', json.dumps(record))
            before = (self.repo/stories.FILE).read_bytes()
            with self.assertRaisesRegex(stories.StoryError, 'Original product outcome remains '+status):
                stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[reference]), self.token)
            self.assertEqual((self.repo/stories.FILE).read_bytes(), before)

    def test_new_review_cannot_omit_assessment_or_substitute_narrow_requirements(self):
        request = copy.deepcopy(self.review_input)
        request.pop('outcomeAssessment')
        with self.assertRaisesRegex(stories.StoryError, 'original product outcome'):
            self.record(request)
        record = self.record()
        for change in ('omit-assessment', 'omit-shared', 'narrow-intent'):
            altered = copy.deepcopy(record)
            if change == 'omit-assessment':
                altered.pop('outcomeAssessment')
            elif change == 'omit-shared':
                altered['originalRequirements']['sharedRequirements'] = []
            else:
                altered['originalRequirements']['intents'][0]['statement'] = 'Only render a frame.'
            reference = self.artifact(change+'.json', json.dumps(altered))
            with self.assertRaisesRegex(stories.StoryError, 'outcome|originalRequirements'):
                stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[reference]), self.token)

    def test_review_receipt_presents_original_context_without_a_second_status_read(self):
        self.mutate('rework', dict(deliveryId='DI-1', reason='Controlled correction.'))
        result = self.mutate('review', dict(deliveryId='DI-1', sourcePaths=['app.py']))
        receipt = stories.compact_result(result, receipt=True, delivery_id='DI-1')
        context = receipt['reviewContext']
        self.assertIn('buyers and support', context['intents'][0]['statement'])
        self.assertEqual(len(context['stories']), 2)
        self.assertTrue(context['sharedRequirements'])

    def test_historical_review_without_new_policy_continues_without_migration(self):
        historical = copy.deepcopy(self.document)
        delivery = historical['deliveries'][0]
        delivery['qualityPlan']['reviewPolicy'].pop('outcomeAssessment')
        delivery['scopeSha256'] = stories.digest(stories._scope(delivery))
        delivery['approval']['scopeSha256'] = delivery['scopeSha256']
        payload = (json.dumps(historical, indent=2)+'\n').encode()
        (self.repo/stories.FILE).write_bytes(payload)
        before = (self.repo/stories.FILE).read_bytes()
        loaded, token = stories.load(self.repo)
        self.assertEqual(loaded, historical)
        self.assertEqual((self.repo/stories.FILE).read_bytes(), before)
        legacy_record = dict(version=1, scopeSha256=delivery['scopeSha256'],
            sources=delivery['productBindings'], implementers=[self.review_input['implementer']],
            reviewer=self.review_input['reviewer'], reviewMode='independent', findings=[])
        reference = self.artifact('legacy-review.json', json.dumps(legacy_record))
        result = stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[reference]), token)
        current = result['document']['deliveries'][0]
        self.assertEqual(current['status'], 'validation')
        self.assertEqual(current['scopeSha256'], delivery['scopeSha256'])
        self.assertNotIn('outcomeAssessment', current['qualityPlan']['reviewPolicy'])

    def test_saved_continuing_review_keeps_bound_versions_immutable(self):
        first = self.cli_with_save()
        first_ref = json.loads(first.stdout)
        first_path = self.repo/first_ref['path']
        before = (first_path.read_bytes(), first_path.stat().st_mtime_ns)
        retry = self.cli_with_save()
        self.assertEqual(json.loads(retry.stdout), first_ref)
        self.assertEqual((first_path.read_bytes(), first_path.stat().st_mtime_ns), before)
        request = {**self.review_input, 'observations': [*self.review_input['observations'],
                   'Continuing review: ordinary consumer output is sufficient; physical display remains unobserved.']}
        second = self.cli_with_save(request)
        second_ref = json.loads(second.stdout)
        self.assertNotEqual(second_ref['path'], first_ref['path'])
        result = stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[second_ref, first_ref]), self.token)
        self.assertEqual(result['document']['deliveries'][0]['status'], 'validation')
        self.assertEqual((first_path.read_bytes(), first_path.stat().st_mtime_ns), before)

    def cli_with_save(self, request=None):
        command = [sys.executable, str(fixture.ROOT/'scripts/aim_stories.py'), '--repo', str(self.repo),
                   'review-record', '--expected-sha256', self.token, '--save']
        output = subprocess.run(command, input=json.dumps(self.review_input if request is None else request),
                                text=True, capture_output=True)
        self.assertEqual(output.returncode, 0, output.stderr)
        return output

    def test_save_rejects_bad_input_or_changed_existing_snapshot_without_overwriting(self):
        reference = json.loads(self.cli_with_save().stdout)
        path = self.repo/reference['path']
        path.write_text('Changed historical evidence.\n')
        files_before = {p.name:p.read_bytes() for p in (self.repo/'.aim').glob('review-*')}
        with self.assertRaisesRegex(stories.StoryError, 'Evidence changed'):
            stories.save_review_record(self.repo, self.record())
        self.assertEqual({p.name:p.read_bytes() for p in (self.repo/'.aim').glob('review-*')}, files_before)
        self.assertEqual(list((self.repo/'.aim').glob('.review-*')), [])

    def test_combined_validation_and_acceptance_prepare_one_scoped_owner_decision(self):
        reference = self.artifact('ready-review.json', json.dumps(self.record()))
        result = stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[reference],
            acceptance=dict(evidence=[self.evidence], criteria=self.criterion_evidence())), self.token)
        delivery = result['document']['deliveries'][0]
        self.assertEqual(result['document']['revision'], self.document['revision']+1)
        self.assertEqual(delivery['status'], 'acceptance')
        self.assertNotIn('acceptance', delivery)
        self.assertEqual(delivery['reviewEvidence'], [reference])
        self.assertTrue(delivery['acceptanceSha256'])
        self.assertEqual(result['nextStep'][0]['operation'], 'accept')

    def test_combined_acceptance_failure_rolls_back_validation_and_retains_all_gates(self):
        reference = self.artifact('ready-review.json', json.dumps(self.record()))
        before = (self.repo/stories.FILE).read_bytes()
        for acceptance, message in ((dict(evidence=[self.evidence], criteria=[]), 'every selected'),
                                    (dict(evidence=[self.evidence], authority={}), 'Unsupported fields')):
            with self.assertRaisesRegex(stories.StoryError, message):
                stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[reference],
                    acceptance=acceptance), self.token)
            self.assertEqual((self.repo/stories.FILE).read_bytes(), before)
        negative = self.record({**self.review_input, 'outcomeAssessment': dict(status='gap', summary='Required editing flow is absent.')})
        bad_ref = self.artifact('bad-review.json', json.dumps(negative))
        with self.assertRaisesRegex(stories.StoryError, 'Original product outcome remains gap'):
            stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[bad_ref],
                acceptance=dict(evidence=[self.evidence], criteria=self.criterion_evidence())), self.token)
        self.assertEqual((self.repo/stories.FILE).read_bytes(), before)

    def test_combined_criteria_from_reuses_report_and_rejects_another_scope(self):
        reference = self.artifact('ready-review.json', json.dumps(self.record()))
        delivery = self.document['deliveries'][0]
        report = dict(qualityCheckVersion='1.0', checks=[],
            context=dict(scopeSha256=delivery['scopeSha256'],
                         productBindingsSha256=stories.digest(delivery['productBindings'])),
            criterionCoverage={s['id']:{ac['id']:'Observed recovery and support outcome.'
                                      for ac in s['acceptanceCriteria']} for s in delivery['stories']})
        wrong = copy.deepcopy(report)
        wrong['context']['scopeSha256'] = '0'*64
        bad = self.artifact('wrong-scope.json', json.dumps(wrong))
        before = (self.repo/stories.FILE).read_bytes()
        with self.assertRaisesRegex(stories.StoryError, 'another approved scope'):
            stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[reference],
                acceptance=dict(evidence=[bad], criteriaFrom=bad)), self.token)
        self.assertEqual((self.repo/stories.FILE).read_bytes(), before)
        good = self.artifact('coverage.json', json.dumps(report))
        result = stories.execute(self.repo, 'validate', dict(deliveryId='DI-1', evidence=[reference],
            acceptance=dict(evidence=[good], criteriaFrom=good)), self.token)
        self.assertEqual(result['document']['deliveries'][0]['status'], 'acceptance')


if __name__ == "__main__":
    unittest.main()
