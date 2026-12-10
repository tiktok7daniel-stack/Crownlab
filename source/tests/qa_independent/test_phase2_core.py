"""Read actual function bodies without importing Qt, network or emulator modules."""
import copy
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from test_baseline_regressions import extract_function

SOURCE = Path(__file__).resolve().parents[2]


def fn(rel, name, env=None, cls=None):
    return extract_function(SOURCE / rel, name, cls, env)


class Phase2Core(unittest.TestCase):
    def test_settings_valid_merge(self):
        merge = fn("src/settings.py", "_merge", {"copy": copy})
        merge.__globals__["_merge"] = merge
        self.assertEqual(merge({"x": {"a": 1, "b": 2}}, {"x": {"a": 3}}),
                         {"x": {"a": 3, "b": 2}})

    def test_settings_non_object_recovers(self):
        merge = fn("src/settings.py", "_merge", {"copy": copy})
        self.assertEqual(merge({"x": 1}, ["invalid"]), {"x": 1})

    def test_deck_storage_non_object_recovers(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "deck.json"
            path.write_text("[]", encoding="utf-8")
            load = fn("src/royale/deck_library.py", "_load", {"STORE": path, "json": json})
            self.assertEqual(load().get("custom"), [])

    def test_deck_storage_missing_recovers(self):
        with tempfile.TemporaryDirectory() as d:
            load = fn("src/royale/deck_library.py", "_load", {"STORE": Path(d)/"missing", "json": json})
            self.assertEqual(load().get("custom"), [])

    def test_failed_blocking_save_is_not_clean(self):
        save = fn("src/qt_ui/store.py", "save_blocking", {"json": json}, "Store")
        dirty = []
        stub = SimpleNamespace(_timer=SimpleNamespace(stop=lambda: None), account="qa", _settings_account="qa",
                               S={"x": 1}, APP={"y": 2}, _saved_S="old", _saved_APP="old",
                               api=SimpleNamespace(request=lambda *a, **k: {"ok": False, "error": "offline"}),
                               _set_dirty=dirty.append)
        try:
            save(stub)
        except (OSError, RuntimeError, ValueError):
            pass  # explicit failure is acceptable
        self.assertNotIn(False, dirty)
        self.assertEqual(stub._saved_APP, "old")

    def test_startup_pid_must_be_integer(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "status.json"
            path.write_text('{"pid": 42.0, "ready": true}', encoding="utf-8")
            relay = fn("src/startup_status.py", "relay_window_status",
                       {"_done": False, "os": os, "json": json, "ready": lambda: True, "failed": lambda *a: False})
            self.assertFalse(relay(path, 42))
            path.write_text('{"pid": 42, "ready": true}', encoding="utf-8")
            self.assertTrue(relay(path, 42))

    def test_update_metadata_non_object_rejected_cleanly(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "PACKAGE.json").write_text("[]", encoding="utf-8")
            metadata = fn("src/royale/update_transaction.py", "metadata", {"json": json, "version_tuple": lambda v: (8, 1, 0)})
            with self.assertRaises(ValueError):
                metadata(root)

    def test_mumu_display_boundaries(self):
        profile = (1080, 1920, 270)
        matches = fn("src/royale/display_profile.py", "display_matches", {"REQUIRED_DISPLAY": profile})
        validate = fn("src/royale/mumu_setup_service.py", "validate_display", {"display_matches": matches})
        self.assertEqual(validate(*profile), profile)
        for args in [(1080, 1920, True), (1080, 1920, 269), (1080, 1920, 271), (1920, 1080, 270), (540, 960, 120), (720, 720, 240)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                validate(*args)


if __name__ == "__main__":
    unittest.main()
