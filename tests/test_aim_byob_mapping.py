"""Portable field discovery, extraction and ambiguity handling."""
import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from aim_byob_mapping import discover, extract, validate_mapping


class FieldMappingTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(id=45, number=13, fields=dict(summary="Retry", description=None,
                                                     status=dict(name="Open"), updatedAt=120),
                        author=dict(id=12, name="Sam", url="https://example.org/person"))
        self.paths = dict(uid="id", key="number", title="fields.summary", body="fields.description",
                          revision="fields.updatedAt", state="fields.status.name")

    def test_extract_real_values_with_no_extra_fields_or_side_effects(self):
        rows = [self.row, dict(self.row, id=46, number=14)]
        rows[1]["fields"] = dict(self.row["fields"], description="Recover", updatedAt=121)
        original = copy.deepcopy(rows)
        report = discover(rows)
        self.assertEqual(report, dict(mapping=self.paths, missing=[], ambiguous={}))
        self.assertEqual(extract(rows[1], report["mapping"]), dict(uid="46", key="14", title="Retry",
                         body="Recover", revision="121", state="Open", url=""))
        self.assertEqual(extract(rows[0], report["mapping"])["body"], "")
        self.assertEqual(rows, original)

    def test_bool_state_uid_default_and_override(self):
        row = dict(id="old", token=99, name="Retry", details="", done=False, version=0,
                   fields={"Team ID": 72}, web_url="https://example.org/1")
        mapping = discover([row], mapping=dict(uid="token", source="fields.Team ID"))["mapping"]
        self.assertEqual(extract(row, mapping), dict(uid="99", key="99", title="Retry", body="",
                         revision="0", state="false", url=row["web_url"], source="72"))
        self.assertEqual(extract(dict(row, done=True), mapping)["state"], "true")

    def test_ambiguity_uses_explicit_path_only(self):
        row = dict(self.row, primary=dict(title="A"), alternate=dict(title="B"))
        del row["fields"]["summary"]
        report = discover([row])
        self.assertEqual(report["ambiguous"], {"title": ["alternate.title", "primary.title"]})
        self.assertNotIn("title", report["mapping"])
        with self.assertRaises(ValueError):
            extract(row, report["mapping"])
        fixed = discover([row], mapping=dict(title="primary.title"))
        self.assertEqual(fixed["ambiguous"], {})
        self.assertEqual(extract(row, fixed["mapping"])["title"], "A")

    def test_missing_and_unusable_across_samples(self):
        incomplete = dict(self.row, id=47, fields={"summary": 4})
        report = discover([self.row, incomplete])
        self.assertEqual(set(report["missing"]), {"title", "body", "state", "revision"})
        with self.assertRaises(ValueError):
            extract(incomplete, self.paths)
        for samples in ([], [None], [self.row, "x"], {}):
            with self.assertRaises(ValueError):
                discover(samples)

    def test_only_simple_paths_with_distinct_fields(self):
        for path in ("", "a..b", "id()", "__class__", "fields[0]", "foo/bar", None, ["id"]):
            with self.subTest(path=path), self.assertRaises(ValueError):
                discover([self.row], mapping=dict(uid=path))
        for bad in (dict(title="id"), dict(provider="id"), dict(title="fields.nonexistent")):
            with self.assertRaises(ValueError):
                extract(self.row, dict(self.paths, **bad))
        self.assertEqual(extract(self.row, dict(self.paths, key="id"))["key"], "45")

    def test_non_scalar_values_and_empty_id_rejected(self):
        for value in (True, 1.0, {}, None, "  "):
            with self.assertRaises(ValueError):
                extract(dict(self.row, id=value), self.paths)
        for value in ([], {}, "", None):
            with self.assertRaises(ValueError):
                extract(dict(self.row, origin=value), dict(self.paths, source="origin"))

    def test_examples_from_different_schema_shapes(self):
        rows = [
            (dict(title="Retry", body="", id=75, issue_number=2, updated_at="now", state="open", url="u"),
             dict(uid="id", key="issue_number", title="title", body="body", revision="updated_at",
                  state="state", url="url")),
            (dict(name="Retry", description="...", id="x", listId="l", lastActivityAt="now",
                  shortUrl="u", boardId="s"),
             dict(uid="id", title="name", body="description", state="listId",
                  revision="lastActivityAt", url="shortUrl", source="boardId")),
            (dict(title="Retry", content={"markdown": "..."}, id="x",
                  namespace_properties={"status": "Review"}, updated_at=9),
             dict(uid="id", title="title", body="content.markdown",
                  state="namespace_properties.status", revision="updated_at")),
        ]
        for row, expected in rows:
            with self.subTest(row=row):
                self.assertEqual(discover([row]), dict(mapping=expected, missing=[], ambiguous={}))
                self.assertEqual(validate_mapping(expected), expected)
                self.assertEqual(extract(row, expected)["title"], "Retry")

    def test_declared_paths_and_duplicate_aliases(self):
        for mapping in (None, {}, dict(self.paths, body="fields.summary"), dict(self.paths, key="x[y]")):
            with self.assertRaises(ValueError):
                validate_mapping(mapping)
        row = dict(self.row, name="A", subject="B", listId=1, columnId=2)
        report = discover([row])
        self.assertEqual(report["ambiguous"], {"title": ["name", "subject"], "state": ["columnId", "listId"]})
        with self.assertRaises(ValueError):
            discover([row], mapping=dict(title="subject", body="subject"))
        with self.assertRaises(ValueError):
            discover([row], mapping=dict(title="missing"))

    def test_uid_and_key_can_share_one_path_but_distinct_rows_require_unique_ids(self):
        declared = discover([self.row], mapping={"key": "id"})
        self.assertEqual(declared["mapping"]["uid"], "id")
        with self.assertRaises(ValueError):
            discover([self.row, dict(self.row, number=14, id="45")])
