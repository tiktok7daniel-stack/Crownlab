"""Isolated QA regressions; no Qt, backend network or user files."""
import ast
import copy
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
import warnings

SOURCE = Path(__file__).resolve().parents[1]
def fn(rel, name, env, cls=None):
    nodes=ast.parse((SOURCE/rel).read_text(encoding="utf-8")).body
    if cls:
        nodes=next(n.body for n in nodes if isinstance(n,ast.ClassDef) and n.name==cls)
    node=next(n for n in nodes if isinstance(n,ast.FunctionDef) and n.name==name)
    node.decorator_list=[]
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),rel,"exec"),env)
    return env[name]

class RecoveryContracts(unittest.TestCase):
    def test_settings_and_deck_recover_without_overwrite(self):
        merge=fn("src/settings.py","_merge",{"copy":copy})
        self.assertEqual(merge({"x":1},["invalid"]),{"x":1})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.json"
            p.write_text("[]",encoding="utf-8")
            read=fn("src/settings.py","_read",{"json":json})
            load=fn("src/royale/deck_library.py","_load",{"json":json,"STORE":p})
            with warnings.catch_warnings():
                warnings.simplefilter("ignore",RuntimeWarning)
                self.assertEqual(read(p),{})
                self.assertEqual(load()["custom"],[])
            for call in (lambda:read(p,strict=True),lambda:load(strict=True)):
                with self.assertRaises(ValueError):call()
            self.assertEqual(p.read_text(encoding="utf-8"),"[]")
            p.write_text('{"custom": [null]}',encoding="utf-8")
            with self.assertRaises(ValueError):load(strict=True)

    def test_save_rejection_preserves_dirty_and_snapshots(self):
        save=fn("src/qt_ui/store.py","save_blocking",{"json":json},"Store")
        stub=SimpleNamespace(_timer=SimpleNamespace(stop=lambda:None),account="qa",_settings_account="qa",
            S={"x":1},APP={"y":2},_saved_S="old",_saved_APP="old",dirty=True,
            api=SimpleNamespace(request=lambda *a,**k:{"ok":False,"error":"offline"}))
        stub._set_dirty=lambda v:setattr(stub,"dirty",v)
        self.assertFalse(save(stub))
        self.assertTrue(stub.dirty)
        self.assertEqual((stub._saved_S,stub._saved_APP),("old","old"))
        stub.api.request=lambda *a,**k:{"ok":True}
        self.assertTrue(save(stub))
        self.assertFalse(stub.dirty)

    def test_status_and_metadata_reject_wrong_types(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p=root/"status.json"
            relay=fn("src/startup_status.py","relay_window_status",{"json":json,"os":os,"_done":False,"ready":lambda:True,"failed":lambda *a:False})
            p.write_text('{"pid":42.0,"ready":true}',encoding="utf-8")
            self.assertFalse(relay(p,42))
            p.write_text('{"pid":42,"ready":true}',encoding="utf-8")
            self.assertTrue(relay(p,42))
            (root/"PACKAGE.json").write_text("[]",encoding="utf-8")
            meta=fn("src/royale/update_transaction.py","metadata",{"json":json,"version_tuple":lambda v:(8,1,0)})
            with self.assertRaises(ValueError):meta(root)
