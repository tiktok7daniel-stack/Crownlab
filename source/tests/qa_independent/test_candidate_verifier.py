import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("qa_verify", SOURCE / "scripts/qa/verify_candidate.py")
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)
COMMIT = "a" * 40


class CandidateAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "installed"
        self.root.mkdir()
        for rel in qa.REQUIRED:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture")
        (self.root / "PACKAGE.json").write_text(json.dumps({
            "commit": COMMIT, "version": "8.1.0", "distribution_build": "fresh-source",
            "auto_apply": False, "production_approved": False}), encoding="utf-8")
        self.expected = Path(self.tmp.name) / "trusted.json"
        self.manifest = {"schema": 1, "commit": COMMIT, "version": "8.1.0", "files": [
            {"path": rel, "size": (self.root / rel).stat().st_size,
             "sha256": hashlib.sha256((self.root / rel).read_bytes()).hexdigest()}
            for rel in sorted(qa.REQUIRED)]}
        self.save_manifest()

    def save_manifest(self):
        data = json.dumps(self.manifest)
        self.expected.write_text(data, encoding="utf-8")
        (self.root / qa.MANIFEST).write_text(data, encoding="utf-8")

    def verify(self):
        return qa.verify(self.root, self.expected, COMMIT, "8.1.0")

    def test_exact_fixture(self):
        self.assertEqual(self.verify()["status"], "PASS")

    def test_tampering_same_length(self):
        (self.root / "Crownlab.exe").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.verify()

    def test_extra_file(self):
        (self.root / "old.dll").write_bytes(b"x")
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_file(self):
        (self.root / "Crownlab.exe").unlink()
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_commit(self):
        with self.assertRaises(ValueError):
            qa.verify(self.root, self.expected, "b" * 40, "8.1.0")

    def test_manifest_not_self_trusted(self):
        with self.assertRaises(ValueError):
            qa.verify(self.root, self.root / qa.MANIFEST, COMMIT, "8.1.0")

    def test_windows_unsafe_paths(self):
        for rel in ("../outside", "C:/outside", "dir/NUL.txt", "a//b", "foo:stream", "dir/COM1", "x/../y"):
            with self.subTest(rel=rel), self.assertRaises(ValueError):
                qa.check_path(rel)

    def test_case_collision(self):
        self.manifest["files"].append({"path": "APP/other.txt", "size": 0, "sha256": "0"*64})
        self.save_manifest()
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_manifest(self):
        (self.root / qa.MANIFEST).write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.verify()


if __name__ == "__main__":
    unittest.main()
