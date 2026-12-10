"""Isolated optional-workbench lifecycle contract (no Qt, no build)."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

SOURCE = Path(__file__).resolve().parents[1]
def method(name, env):
    tree = ast.parse((SOURCE / "src/qt_ui/ultimate/window.py").read_text(encoding="utf-8"))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "UltimateWindow")
    node = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<workbench contract>", "exec"), env)
    return env[name]

class WorkbenchStartupContract(unittest.TestCase):
    def test_optional_page_constructs_only_once_on_demand(self):
        calls = []
        placeholder = SimpleNamespace(deleteLater=lambda: calls.append("delete"))
        page = object()
        stub = SimpleNamespace(defer_workbench_pages=True, _deferred_pages={}, pages={})
        factory = lambda owner: calls.append("create") or page
        optional = method("_optional_page", {"QWidget": lambda: placeholder})
        stub.pages["cards"] = optional(stub, "cards", factory)
        self.assertEqual(calls, [])
        stub.u_stack = SimpleNamespace(indexOf=lambda old: 2,
            insertWidget=lambda index, new: calls.append(("insert", index, new)),
            removeWidget=lambda old: calls.append(("remove", old)))
        materialize = method("_materialize_page", {})
        self.assertIs(materialize(stub, "cards"), page)
        self.assertIs(materialize(stub, "cards"), page)
        self.assertEqual(calls.count("create"), 1)
        self.assertEqual(calls.count("delete"), 1)
        self.assertEqual(stub._deferred_pages, {})

    def test_eager_native_face_unchanged(self):
        stub = SimpleNamespace(defer_workbench_pages=False, _deferred_pages={})
        result = object()
        self.assertIs(method("_optional_page", {})(stub, "cards", lambda owner: result), result)
        self.assertEqual(stub._deferred_pages, {})

    def test_constructor_failure_retains_placeholder(self):
        old = object()
        def fail(owner):
            raise RuntimeError("fixture")
        stub = SimpleNamespace(pages={"cards": old}, _deferred_pages={"cards": fail})
        with self.assertRaises(RuntimeError):
            method("_materialize_page", {})(stub, "cards")
        self.assertIs(stub.pages["cards"], old)
        self.assertIs(stub._deferred_pages["cards"], fail)
