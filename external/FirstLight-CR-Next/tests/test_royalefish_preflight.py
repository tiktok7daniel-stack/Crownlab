import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from royalefish_preflight import inspect_file


class RoyaleFishPreflightTests(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(inspect_file(d, "model.pt")["status"], "missing")

    def test_lfs_pointer(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "model.pt").write_text("version https://git-lfs.github.com/spec/v1\n")
            self.assertEqual(inspect_file(d, "model.pt")["status"], "lfs-pointer")

    def test_hash_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            payload = b"fixture only, not a checkpoint"
            (Path(d) / "model.pt").write_bytes(payload)
            result = inspect_file(d, "model.pt")
            self.assertEqual(result["status"], "present")
            self.assertEqual(result["bytes"], len(payload))
            self.assertEqual(result["sha256"], hashlib.sha256(payload).hexdigest())

    def test_path_escape(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                inspect_file(d, "../model.pt")


if __name__ == "__main__":
    unittest.main()
