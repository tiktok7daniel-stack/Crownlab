import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from model_inventory import compatible, inspect


class ModelInventoryTests(unittest.TestCase):
    def setUp(self):
        self.model = {"id": "test", "runtime": "royalefish-16635",
                      "card_data": "16.635", "path": "model.pt"}

    def test_same_profile(self):
        self.assertTrue(compatible(self.model, "royalefish-16635", "16.635"))

    def test_cross_version(self):
        self.assertFalse(compatible(self.model, "royalefish-16635", "15.535"))
        self.assertFalse(compatible(self.model, "firstlight-original", "16.635"))

    def test_missing_and_pointer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(inspect(self.model, root)["status"], "missing")
            (root / "model.pt").write_text("version https://git-lfs.github.com/spec/v1\n")
            self.assertEqual(inspect(self.model, root)["status"], "lfs-pointer")

    def test_present_is_not_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "model.pt").write_bytes(b"test fixture, not a model")
            self.assertEqual(inspect(self.model, root, True)["status"], "present-not-load-tested")
            self.assertEqual(len(inspect(self.model, root, True)["sha256"]), 64)

    def test_path_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                inspect({**self.model, "path": "../model.pt"}, Path(directory))


if __name__ == "__main__":
    unittest.main()
