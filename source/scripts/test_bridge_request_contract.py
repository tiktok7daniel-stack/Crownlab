"""Isolated request dispatcher regression tests; never invoke real actions."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

def request_method():
    path = Path(__file__).resolve().parents[1] / "src/qt_ui/web/bridge.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Bridge")
    fn = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "request")
    fn.decorator_list = []
    env = {"json": json}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), str(path), "exec"), env)
    return env["request"]

class RequestContract(unittest.TestCase):
    def setUp(self):
        self.calls, self.answers = [], []
        self.bridge = SimpleNamespace(
            actions={"harmless": lambda *args: self.calls.append(args)},
            answered=SimpleNamespace(emit=lambda rid, payload: self.answers.append((rid, json.loads(payload)))),
            _wrap=lambda fn: json.dumps({"data": fn()}))
        self.bridge._start_mumu = lambda *args: self.calls.append(args)
        self.bridge._select_emulator = lambda *args: self.calls.append(args)
        self.request = request_method()

    def test_invalid_args_never_dispatch(self):
        for action in ("harmless", "setup_check", "select_emulator", "unknown"):
            for payload in ("[", "", "null", "true", "42", '"text"', "{}", '{"x":1}'):
                with self.subTest(action=action, payload=payload):
                    self.answers.clear()
                    self.request(self.bridge, "test", action, payload)
                    self.assertEqual(self.calls, [])
                    self.assertEqual(len(self.answers), 1)
                    self.assertEqual(self.answers[0][0], "test")
                    self.assertIn("error", self.answers[0][1])

    def test_valid_array_dispatches_once(self):
        self.request(self.bridge, "one", "harmless", "[]")
        self.request(self.bridge, "two", "harmless", '[1,"x"]')
        self.assertEqual(self.calls, [(), (1, "x")])
        self.assertEqual(self.answers, [("one", {"data": None}), ("two", {"data": None})])

if __name__ == "__main__":
    unittest.main()
