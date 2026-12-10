"""Fixture-only tests of the read-only local simulator inventory."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from royale.crforge_preflight import TABLES, inventory, locked_tables


class CRForgePreflightTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.engine = self.root / "crforge"
        self.cache = self.root / "cache"
        self.python = self.root / "python.exe"
        self.java = self.root / "java.exe"
        self.javac = self.root / "javac.exe"

    def write(self, file, value="fixture"):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(value, encoding="utf-8")

    def snapshot(self):
        return inventory(self.engine, self.python, self.cache, self.java, self.javac)

    def complete(self):
        self.write(self.engine / "crforge-data.lock", "version=17.456")
        self.write(self.cache / "tables/17.456/build.properties")
        self.write(self.cache / "tables/99.999/build.properties")
        for table in TABLES:
            self.write(self.cache / "tables/17.456" / (table + ".json"), json.dumps(
                {"id": 1, "rows": {"test": {"index": 0}}}))
        for path in (self.python, self.java, self.javac,
                     self.engine / "env/build/install/env/lib/env.jar",
                     self.engine / "desktop/build/install/desktop/lib/desktop.jar",
                     self.engine / "desktop/src/main/java/org/crforge/desktop/screen/DebugGameScreen.java",
                     self.engine / "desktop/src/main/java/org/crforge/desktop/battle/BattleSession.java"):
            self.write(path)

    def test_missing_everything(self):
        out = self.snapshot()
        self.assertFalse(any(c["present"] for c in out["checks"]))
        self.assertFalse(out["headless_files_ready"])
        self.assertFalse(out["visualizer_files_ready"])
        self.assertFalse(out["runtime_verified"])

    def test_pinned_not_newest_and_never_runtime_verified(self):
        self.complete()
        out = self.snapshot()
        self.assertEqual(out["data_version"], "17.456")
        for key in ("headless_files_ready", "visualizer_files_ready", "model_visualizer_files_ready"):
            self.assertTrue(out[key])
        self.assertFalse(out["runtime_verified"])

    def test_corrupt_table(self):
        self.complete()
        self.write(self.cache / "tables/17.456/spells_other.json", "{broken")
        self.assertFalse(self.snapshot()["headless_files_ready"])
        self.assertFalse(self.snapshot()["visualizer_files_ready"])

    def test_missing_compiler_only_blocks_model_visualizer(self):
        self.complete()
        self.javac.unlink()
        out = self.snapshot()
        self.assertTrue(out["headless_files_ready"])
        self.assertTrue(out["visualizer_files_ready"])
        self.assertFalse(out["model_visualizer_files_ready"])

    def test_invalid_lock_does_not_escape_cache(self):
        self.complete()
        self.write(self.cache / "outside/build.properties")
        self.write(self.engine / "crforge-data.lock", "version=../outside")
        self.assertIsNone(locked_tables(self.engine, self.cache))

    def test_empty_jar_not_present(self):
        self.complete()
        self.write(self.engine / "env/build/install/env/lib/env.jar", "")
        self.assertFalse(self.snapshot()["headless_files_ready"])
        self.assertTrue(self.snapshot()["visualizer_files_ready"])


if __name__ == "__main__":
    unittest.main()
