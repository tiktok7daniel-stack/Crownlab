import tempfile
import unittest
from pathlib import Path
from audit_reference_payload import inventory, compare


class AuditTests(unittest.TestCase):
    def test_normalization_missing_and_difference(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "reference", Path(tmp) / "candidate"
            for root in (a, b):
                (root / "live_client").mkdir(parents=True)
            (a / "live_client" / "same.py").write_bytes(b"x = 1\r\n")
            (b / "live_client" / "same.py").write_bytes(b"x = 1\n")
            (a / "live_client" / "changed.py").write_bytes(b"x = 1")
            (b / "live_client" / "changed.py").write_bytes(b"x = 2")
            (a / "live_client" / "missing.py").write_bytes(b"pass")
            (b / "live_client" / "extra.py").write_bytes(b"pass")
            report = compare(inventory(a), inventory(b))
            self.assertEqual(report["counts"], dict(match=1, missing=1, different=1, extra=1))
            self.assertFalse(report["runtime_verified"])
            self.assertFalse(report["weights_present"]["reference"])
            self.assertFalse(report["weights_present"]["candidate"])

    def test_invalid_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                inventory(tmp)


if __name__ == "__main__":
    unittest.main()
