"""Fault injection against actual product function bodies in temporary directories.
No real disks filled, user data, network, game, installer, or Qt processes.
"""
import ast
import copy
import errno
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import warnings
from test_baseline_regressions import extract_function

SOURCE = Path(__file__).resolve().parents[2]

def functions(rel, names, env):
    path = SOURCE / rel
    tree = ast.parse(path.read_text(encoding="utf-8"))
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    if {n.name for n in body} != set(names):
        raise AssertionError("Missing target function")
    exec(compile(ast.fix_missing_locations(ast.Module(body=body, type_ignores=[])), str(path), "exec"), env)
    return env

def version(v):
    if not isinstance(v, str) or not re.fullmatch(r"v\d+\.\d+\.\d+", v):
        raise ValueError("fixture version")
    return tuple(map(int,v[1:].split(".")))

class FaultRecovery(unittest.TestCase):
    def test_settings_corruption_preserved_and_strict_write_refused(self):
        env = functions("src/settings.py", ["_merge","_read","_write"], {"copy":copy,"json":json,"os":os,"time":time})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"settings.json"
            for bad in (b"{",b"[]",b"null",b"42"):
                p.write_bytes(bad)
                with warnings.catch_warnings(record=True) as seen:
                    warnings.simplefilter("always")
                    self.assertEqual(env["_read"](p),{})
                    self.assertTrue(seen)
                with self.assertRaises(ValueError): env["_write"](p,{"fixture":1})
                self.assertEqual(p.read_bytes(),bad)
            self.assertEqual(env["_merge"]({"nested":{"a":1}},{"nested":[]}),{"nested":{"a":1}})
    
    def test_settings_enospc_before_replace_preserves_original(self):
        env=functions("src/settings.py",["_read","_write"],{"json":json,"os":os,"time":time})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"settings.json"; p.write_text('{"old":1}')
            with patch.object(os,"replace",side_effect=OSError(errno.ENOSPC,"synthetic disk full")):
                with self.assertRaises(OSError): env["_write"](p,{"new":2})
            self.assertEqual(json.loads(p.read_text()),{"old":1})
            env["_write"](p,{"new":2})
            self.assertEqual(json.loads(p.read_text()),{"new":2})

    def test_deck_nested_corruption_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"deck.json"
            env=functions("src/royale/deck_library.py",["_load","_save"],{"STORE":p,"json":json})
            for bad in ('[]','{"custom":{}}','{"favorites":[3]}','{"active":{"cards":{}}}'):
                p.write_text(bad)
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    self.assertEqual(env["_load"]()["custom"],[])
                with self.assertRaises(ValueError): env["_save"]({"custom":[]})
                self.assertEqual(p.read_text(),bad)
            p.write_text('{}')
            env["_save"]({"custom":[],"favorites":[],"active":None})
            self.assertEqual(env["_load"]()["favorites"],[])

    def test_save_partial_failure_and_successful_retry(self):
        save=extract_function(SOURCE/"src/qt_ui/store.py","save_blocking","Store",{"json":json})
        calls=[]
        results=iter([{"ok":True},{"ok":False,"error":"offline"},{"ok":True},{"ok":True}])
        def request(*args,**kwargs):
            calls.append(args[1]); return next(results)
        stub=SimpleNamespace(_timer=SimpleNamespace(stop=lambda:None),account="qa",_settings_account="qa",S={"x":1},APP={"y":2},_saved_S="old",_saved_APP="old",dirty=True,api=SimpleNamespace(request=request))
        stub._set_dirty=lambda v:setattr(stub,"dirty",v)
        self.assertFalse(save(stub)); self.assertTrue(stub.dirty)
        self.assertEqual((stub._saved_S,stub._saved_APP),("old","old"))
        self.assertTrue(save(stub)); self.assertFalse(stub.dirty)
        self.assertEqual(len(calls),4)

    def transaction(self):
        return functions("src/royale/update_transaction.py",["safe_child","atomic_write","current","metadata","validate_package","journal","recover","apply_reviewed"],
            {"json":json,"os":os,"re":re,"secrets":secrets,"Path":Path,"version_tuple":version,
             "POINTER":"crownlab-current.txt","JOURNAL":"crownlab-update-journal.json",
             "NAME":re.compile(r"v\d+\.\d+\.\d+-[0-9a-f]{16}")})
    def package(self, root, tag):
        root.mkdir(parents=True,exist_ok=True)
        (root/"PACKAGE.json").write_text(json.dumps({"release_tag":tag}))
        for rel in ("Crownlab.exe","app/src/main.py","app/web/dist/index.html","runtime/python/pythonw.exe"):
            p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b"fixture")

    def test_update_faults_keep_previous_pointer_and_synthetic_data(self):
        for fault in ("stage","health","pointer"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as d:
                root=Path(d); self.package(root,"v8.0.0")
                data=root/"synthetic-settings.json";data.write_bytes(b'{"keep":true}')
                env=self.transaction(); real=env["atomic_write"]
                def atomic(p,b):
                    if fault=="pointer" and p.name==env["POINTER"]: raise OSError(errno.ENOSPC,"fixture")
                    return real(p,b)
                env["atomic_write"]=atomic
                def stage(p):
                    if fault=="stage": raise OSError(errno.ENOSPC,"fixture")
                    self.package(p,"v8.1.0")
                result=env["apply_reviewed"](root,"v8.0.0","v8.1.0",stage,lambda p:fault!="health")
                self.assertEqual(result["state"],"rolled_back")
                self.assertIsNone(env["current"](root))
                self.assertEqual(data.read_bytes(),b'{"keep":true}')
                self.assertEqual(env["recover"](root)["state"],"rolled_back")

    def test_interruption_after_pointer_commit_recovers_committed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.package(root,"v8.0.0")
            env=self.transaction();real=env["journal"]
            def journal(root,row):
                if row["phase"]=="committed":raise OSError(errno.ENOSPC,"fixture")
                return real(root,row)
            env["journal"]=journal
            with self.assertRaises(OSError):
                env["apply_reviewed"](root,"v8.0.0","v8.1.0",lambda p:self.package(p,"v8.1.0"),lambda p:True)
            self.assertEqual(env["recover"](root)["state"],"committed")

    def test_repeated_synthetic_child_lifecycle(self):
        stop=extract_function(SOURCE/"src/royale/update_supervisor.py","stop_child",globals_={"subprocess":subprocess})
        for i in range(12):
            with subprocess.Popen([sys.executable,"-c","import time; time.sleep(20)"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as child:
                try:
                    stop(child)
                    self.assertIsNotNone(child.poll())
                finally:
                    if child.poll() is None:child.kill();child.wait(timeout=5)

    def test_fixture_crash_then_restart_and_readiness(self):
        wait=extract_function(SOURCE/"src/royale/update_supervisor.py","wait_ready",globals_={"time":time,"json":json})
        stop=extract_function(SOURCE/"src/royale/update_supervisor.py","stop_child",globals_={"subprocess":subprocess})
        with tempfile.TemporaryDirectory() as d:
            status=Path(d)/"ready.json"
            crash=subprocess.Popen([sys.executable,"-c","raise SystemExit(7)"])
            try:
                self.assertEqual(crash.wait(timeout=5),7)
                self.assertFalse(wait(crash,status,timeout=2))
            finally:
                stop(crash)
            code="import json,os,sys,time; from pathlib import Path; Path(sys.argv[1]).write_text(json.dumps({'pid':os.getpid(),'ready':True})); time.sleep(20)"
            fresh=subprocess.Popen([sys.executable,"-c",code,str(status)])
            try:
                self.assertTrue(wait(fresh,status,timeout=5))
                self.assertIsNone(fresh.poll())
            finally:
                stop(fresh)

    def test_rollback_preserves_existing_activated_version_and_data(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); self.package(root,"v8.0.0")
            env=self.transaction()
            old=env["apply_reviewed"](root,"v8.0.0","v8.1.0",lambda p:self.package(p,"v8.1.0"),lambda p:True)["active"]
            data=root/"synthetic-decks.json";data.write_bytes(b'{"keep":true}')
            old_marker=(root/env["POINTER"]).read_bytes()
            result=env["apply_reviewed"](root,"v8.1.0","v8.2.0",lambda p:self.package(p,"v8.2.0"),lambda p:False)
            self.assertEqual(result,{"state":"rolled_back","active":old})
            self.assertEqual((root/env["POINTER"]).read_bytes(),old_marker)
            self.assertEqual(data.read_bytes(),b'{"keep":true}')
            self.assertEqual(env["metadata"](env["safe_child"](root,old)),"v8.1.0")

    def test_legacy_frozen_guard_blocks_before_network(self):
        apply=extract_function(SOURCE/"src/updater.py","apply",globals_={"sys":SimpleNamespace(frozen=True)})
        with self.assertRaises(RuntimeError): apply()
        # This is not a proof that a source-based installed app sets sys.frozen.
        
    def test_legacy_packaged_http_route_must_not_dispatch_legacy_apply(self):
        # The route's __file__ points into a synthetic installed tree without .git.
        # Substitute a harmless fake updater; never call the real network/archive routine.
        called=[]
        fake=SimpleNamespace(apply=lambda: (called.append(True) or {"changed":0}))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            source=root/"app/src/gui_server/gui_server.py"
            source.parent.mkdir(parents=True)
            (root/"PACKAGE.json").write_text('{"distribution_build":"fresh-source","source":null,"auto_apply":false}')
            route=extract_function(SOURCE/"src/gui_server/gui_server.py","api_update_apply",
                globals_={"Path":Path,"__file__":str(source),"jsonify":lambda obj:obj})
            with patch.dict(sys.modules,{"updater":fake}):
                answer=route()
            self.assertEqual(called,[], "Packaged HTTP endpoint dispatched legacy updater")
            self.assertIs(answer.get("ok"),False)

if __name__=="__main__":unittest.main()
