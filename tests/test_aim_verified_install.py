import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts/aim_verified_install.py"


class VerifiedInstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.source = self.base / "source"
        self.source.mkdir()
        self.target = self.base / "agile-iteration-method"
        self.digest = self.build("1.0.0")

    def build(self, version):
        files = {"SKILL.md": "example " + version, "manifest.json": json.dumps({
            "files": ["SKILL.md", "manifest.json"], "productVersion": version})}
        hashes = {}
        for name, data in files.items():
            (self.source / name).write_bytes(data.encode())
            hashes[name] = hashlib.sha256(data.encode()).hexdigest()
        raw = json.dumps(hashes, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode()).hexdigest()

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-I", "-B", TOOL, *args],
                                text=True, capture_output=True, cwd=self.base)
        self.assertEqual(result.returncode, 0 if ok else 1, result.stderr)
        return result.stdout.strip()

    def install(self, *args, ok=True, version="1.0.0"):
        self.cli("install", "--source", self.source, "--target", self.target,
                 "--version", version, "--sha256", self.digest, *args, ok=ok)

    def test_install_verify_and_replace_exact_previous(self):
        self.assertEqual(self.cli("digest", "--package", self.source, "--version", "1.0.0"), self.digest)
        self.install()
        old = self.digest
        self.digest = self.build("2.0.0")
        self.install(version="2.0.0", ok=False)
        self.install("--replace-sha256", self.digest, version="2.0.0", ok=False)
        self.install("--replace-sha256", old, version="2.0.0")
        self.cli("verify", "--package", self.target, "--version", "2.0.0", "--sha256", self.digest)

    def test_tamper_version_inventory_and_links_fail_closed(self):
        self.install(version="1.0.1", ok=False)
        extra = self.source / "extra"
        extra.write_text("extra")
        self.install(ok=False)
        extra.unlink()
        file = self.source / "SKILL.md"
        file.write_text("changed")
        self.install(ok=False)
        file.unlink()
        self.install(ok=False)
        file.symlink_to("manifest.json")
        self.install(ok=False)
        self.assertFalse(self.target.exists())

    def test_local_change_blocks_replacement(self):
        self.install()
        local = self.target / "SKILL.md"
        local.write_text("preserve")
        self.install("--replace-sha256", self.digest, ok=False)
        self.assertEqual(local.read_text(), "preserve")

    def test_post_install_failure_restores_old_tree(self):
        import importlib.util
        from unittest.mock import patch

        spec = importlib.util.spec_from_file_location("verified", TOOL)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.install()
        updated = self.build("2.0.0")
        verify = module.verify

        def interrupt(path, version, expected):
            if path == self.target and version == "2.0.0":
                raise OSError("Final check interrupted")
            verify(path, version, expected)

        with patch.object(module, "verify", interrupt), self.assertRaises(OSError):
            module.install(self.source, self.target, "2.0.0", updated, self.digest)
        verify(self.target, "1.0.0", self.digest)
