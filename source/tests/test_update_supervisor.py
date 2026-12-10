import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from royale.update_supervisor import consume_request, wait_ready, update_cycle, launch_child, REQUEST
from royale.update_transaction import current

def package(path,tag):
    path.mkdir(parents=True,exist_ok=True)
    (path/"PACKAGE.json").write_text(json.dumps({"release_tag":tag}))
    for rel in ("Crownlab.exe","app/src/main.py","app/web/dist/index.html","runtime/python/pythonw.exe"):
        p=path/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b"fixture only")

class SupervisorContract(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        package(self.root,"v8.1.0")
        self.base="v8.1.0"
        self.target="v8.2.0"

    def test_request_consumed_once_and_stale_rejected(self):
        p=self.root/REQUEST
        p.write_text(json.dumps({"token":"old","installed":self.base,"target":self.target}))
        self.assertIsNone(consume_request(self.root,"new",self.base))
        p.write_text(json.dumps({"token":"new","installed":self.base,"target":self.target}))
        self.assertEqual(consume_request(self.root,"new",self.base),self.target)
        self.assertIsNone(consume_request(self.root,"new",self.base))

    def test_actual_child_readiness(self):
        status=self.root/"ready.json"
        code="import os,json,sys,time; from pathlib import Path; Path(sys.argv[1]).write_text(json.dumps({'pid':os.getpid(),'ready':True})); time.sleep(20)"
        proc=subprocess.Popen([sys.executable,"-I","-c",code,str(status)])
        try:
            self.assertTrue(wait_ready(proc,status,timeout=5))
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    def test_verified_stage_and_fallback_contract(self):
        launches=[]
        def download(installed,target,parent):
            p=Path(parent)/"download"
            p.mkdir()
            return p
        def stage(folder,dest,target):
            package(dest,target)
        def launch(root,dest,qt):
            launches.append(dest)
            if dest!=root:
                raise RuntimeError("fixture failed startup")
            return ("old-fixture-process","token")
        child=update_cycle(self.root,self.base,self.target,download=download,stage=stage,launch=launch)
        self.assertEqual(child[0],"old-fixture-process")
        self.assertEqual(launches[-1],self.root)
        self.assertIsNone(current(self.root))
        self.assertFalse((self.root/"download").exists())
        self.assertTrue((self.root/"Crownlab.exe").is_file())

    def test_verified_stage_activates_ready_candidate(self):
        def download(installed,target,parent):
            p=Path(parent)/"download"
            p.mkdir()
            return p
        def stage(folder,dest,target):
            package(dest,target)
        child=update_cycle(self.root,self.base,self.target,download=download,stage=stage,
                           launch=lambda root,dest,qt:("fixture-process","token"))
        self.assertEqual(child[0],"fixture-process")
        self.assertIsNotNone(current(self.root))

    def test_readiness_marker_requires_verified_child(self):
        python=self.root/"runtime/python/python.exe"
        python.write_bytes(b"fixture only")
        proc=Mock(pid=1234)
        with patch("royale.update_supervisor.subprocess.Popen",return_value=proc), patch("royale.update_supervisor.wait_ready",return_value=True):
            self.assertIs(launch_child(self.root,self.root)[0],proc)
        self.assertIn("GUI readiness verified; pid=1234",(self.root/"crownlab-update.log").read_text())

    def test_failed_readiness_never_writes_success_marker(self):
        python=self.root/"runtime/python/python.exe"
        python.write_bytes(b"fixture only")
        proc=Mock(pid=1234)
        with patch("royale.update_supervisor.subprocess.Popen",return_value=proc), patch("royale.update_supervisor.wait_ready",return_value=False), patch("royale.update_supervisor.stop_child") as stop:
            with self.assertRaises(RuntimeError):
                launch_child(self.root,self.root)
            stop.assert_called_once_with(proc)
        log=(self.root/"crownlab-update.log").read_text()
        self.assertIn("GUI readiness failed",log)
        self.assertNotIn("GUI readiness verified",log)
