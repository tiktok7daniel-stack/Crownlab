import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

from package_archive import archive_application


class ApplicationArchiveTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "core.autocrlf", "false")
        (self.repo / "source").mkdir()
        (self.repo / "source" / "main.py").write_bytes(b"# committed\n")
        (self.repo / "backup.txt").write_text("outside source\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        (self.repo / "source" / "local.txt").write_text("untracked\n", encoding="utf-8")
        (self.repo / "source" / "main.py").write_text("# uncommitted\n", encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True,
                       env={**os.environ, "GIT_CONFIG_COUNT": "0"})

    def test_nested_source_is_rebased_and_excludes_siblings(self):
        dest = self.base / "nested.tar"
        archive_application(self.repo / "source", dest)
        with tarfile.open(dest) as t:
            self.assertEqual(t.getnames(), ["main.py"])
            self.assertEqual(t.extractfile("main.py").read(), b"# committed\n")

    def test_standalone_repo_remains_supported(self):
        dest = self.base / "root.tar"
        archive_application(self.repo, dest)
        with tarfile.open(dest) as t:
            self.assertIn("source/main.py", t.getnames())
            self.assertIn("backup.txt", t.getnames())
            self.assertNotIn("source/local.txt", t.getnames())


if __name__ == "__main__":
    unittest.main()
