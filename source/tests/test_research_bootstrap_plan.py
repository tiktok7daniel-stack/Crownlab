"""Read-only CLI checks; never provision a runtime or contact a game."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "prepare_crforge_research.py"


class ResearchBootstrapPlanTest(unittest.TestCase):
    def run_script(self, root, *args):
        return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root), *args],
                              capture_output=True, text=True, timeout=15)

    def test_plan_is_read_only_for_missing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "research"
            result = self.run_script(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            plan = json.loads(result.stdout)
            self.assertEqual(plan["mode"], "plan_only")
            self.assertEqual(plan["root"], str(root.resolve()))
            self.assertFalse(plan["runtime_verified"])
            self.assertFalse(root.exists())

    def test_plan_does_not_change_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sentinel = root / "keep.txt"
            sentinel.write_text("unchanged", encoding="utf-8")
            result = self.run_script(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(list(root.iterdir()), [sentinel])
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "unchanged")

    @unittest.skipIf(os.name == "nt", "Non-Windows rejection check")
    def test_prepare_and_build_reject_unsupported_platform_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "research"
            for flag in ("--prepare", "--build"):
                with self.subTest(flag=flag):
                    result = self.run_script(root, flag)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Provisioning targets Windows", result.stderr)
                    self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()
