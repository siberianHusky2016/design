"""Exercise release replacement in a disposable Git checkout."""

import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from design.core.release import publish


class ReleaseTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.root, *args])

    def setUp(self):
        checkout = TemporaryDirectory()
        self.addCleanup(checkout.cleanup)
        self.root = Path(checkout.name)
        self.git("init", "-q")
        self.releases = self.root / "releases" / "sample"
        self.releases.mkdir(parents=True)
        self.old = self.releases / "v2.9"
        self.new = self.releases / "v2.10"
        self.stage = self.releases / ".staging" / self.new.name
        self.stage.mkdir(parents=True)
        for name in ("manifest.json", "SHA256SUMS"):
            (self.stage / name).write_text("original")
        publish(self.stage, self.old)
        (self.root / ".gitignore").write_text("*.ignored\n")
        self.git("add", ".")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "--no-gpg-sign",
            "-qm",
            "First release",
        )
        self.stage.mkdir()
        for name in ("manifest.json", "SHA256SUMS"):
            (self.stage / name).write_text("updated")

    def test_upgrade(self):
        publish(self.stage, self.new)
        self.assertFalse(self.old.exists())
        self.assertEqual((self.new / "manifest.json").read_text(), "updated")
        self.assertEqual(
            self.git("show", "HEAD:releases/sample/v2.9/manifest.json"), b"original"
        )

    def test_preserve_changes(self):
        for name in ("notes", "notes.ignored", "manifest.json"):
            with self.subTest(name=name):
                local = self.old / name
                local.write_text("local")
                with self.assertRaises(RuntimeError):
                    publish(self.stage, self.new)
                self.assertEqual(local.read_text(), "local")
                self.assertFalse(self.new.exists())
                local.unlink()

    def test_require_newer_complete_release(self):
        with self.assertRaises(FileExistsError):
            publish(self.stage, self.old)
        with self.assertRaises(ValueError):
            publish(self.stage, self.releases / "v2.8")
        (self.stage / "SHA256SUMS").unlink()
        with self.assertRaises(ValueError):
            publish(self.stage, self.new)
        self.assertTrue(self.old.is_dir())
        self.assertFalse(self.new.exists())
