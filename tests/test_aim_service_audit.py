"""Measure explicit calls separately from mentions and persisted evidence."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
import sys


class AuditTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "experiments/aim-services/audit.py"
        with patch.object(sys, "path", sys.path.copy()):
            self.audit = runpy.run_path(str(path))

    def test_ignore_help_prose_and_embedded_examples(self):
        command = """cat <<'EOF'
python3 aim_route.py --repo .
EOF
python3 aim_stories.py --help && cat aim_engineering.py
echo 'python3 aim_route.py --repo .'
python3 -B /skill/aim_route.py --repo . && git status"""
        self.assertEqual(list(self.audit["commands"](command)), [("aim_route.py", ["--repo", "."])])

    def test_only_completed_commands_with_supporting_output_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            events = Path(tmp) / "events.jsonl"

            def event(status="item.completed", code=0, output='{"route":"direct"}'):
                return json.dumps(dict(type=status, item=dict(type="command_execution", exit_code=code,
                    command="/bin/bash -c 'python3 aim_route.py --repo .'", aggregated_output=output)))

            events.write_text("\n".join([event("item.started"), event(code=1), event(output="")]))
            self.assertFalse(self.audit["phase"](events))
            events.write_text("\n".join([event(), event()]))
            self.assertEqual(self.audit["phase"](events), {"route"})
