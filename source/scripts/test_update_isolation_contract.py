"""Legacy update entrypoint is inert; tests never download or execute an update."""
import ast
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch
SOURCE=Path(__file__).resolve().parents[1]
def extract(rel,name,env):
    p=SOURCE/rel
    tree=ast.parse(p.read_text(encoding="utf-8"))
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
    fn.decorator_list=[]
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),str(p),"exec"),env)
    return env[name]
class UpdateIsolation(unittest.TestCase):
    def test_legacy_http_route_never_dispatches(self):
        calls=[]
        fake=SimpleNamespace(apply=lambda: calls.append(True))
        route=extract("src/gui_server/gui_server.py","api_update_apply",{"jsonify":lambda x:x})
        with patch.dict(sys.modules,{"updater":fake}):
            self.assertIs(route()["ok"],False)
        self.assertEqual(calls,[])
    def test_direct_legacy_apply_fails_before_network(self):
        fn=extract("src/updater.py","apply",{})
        with self.assertRaises(RuntimeError):fn()
    def test_canonical_root_and_escape(self):
        import re
        fn=extract("src/royale/update_transaction.py","safe_child",{"Path":Path,"NAME":re.compile(r"v\d+\.\d+\.\d+-[0-9a-f]{16}")})
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            name="v8.1.0-"+"a"*16
            target=root/"versions"/name
            target.mkdir(parents=True)
            self.assertEqual(fn(root/"versions"/"..",name),target.resolve())
            with self.assertRaises(ValueError):fn(root,"../escape")
