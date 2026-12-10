"""Isolated contract regressions: no Qt, emulator, game, or network activity.

Run against the exact product checkout being assessed. Red tests are real
acceptance failures, not an instruction to weaken the assertion.
"""
import ast
import json
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
import unittest

SOURCE = Path(__file__).resolve().parents[2]


def extract_function(path, name, class_name=None, globals_=None):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    scope = tree.body
    if class_name:
        scope = next(n.body for n in scope if isinstance(n, ast.ClassDef) and n.name == class_name)
    fn = next(n for n in scope if isinstance(n, ast.FunctionDef) and n.name == name)
    fn.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    env = dict(globals_ or {})
    exec(compile(module, str(path), "exec"), env)
    return env[name]


class BaselineRegressions(unittest.TestCase):
    def test_windows_reserved_device_names_rejected(self):
        safe_rel = extract_function(SOURCE / "scripts/build_source_candidate.py", "safe_rel",
                                    globals_={"PurePosixPath": PurePosixPath})
        for name in ("NUL.txt", "dir/CON", "COM1.log"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_rel(name)

    def test_malformed_bridge_request_does_not_dispatch(self):
        req = extract_function(SOURCE / "src/qt_ui/web/bridge.py", "request", "Bridge",
                               {"json": json})
        dispatched, answers = [], []
        dummy = SimpleNamespace(
            actions={"harmless": lambda: dispatched.append(True)},
            answered=SimpleNamespace(emit=lambda rid, payload: answers.append(json.loads(payload))),
            _wrap=lambda fn: json.dumps({"data": fn()}))
        req(dummy, "qa-1", "harmless", "[")
        self.assertEqual(dispatched, [], "Malformed JSON must not invoke even zero-argument actions")
        self.assertEqual(len(answers), 1)
        self.assertIn("error", answers[0])


if __name__ == "__main__":
    unittest.main()
