import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import startup_status as S

class StartupStatusContract(unittest.TestCase):
    def setUp(self):
        S._done=False
        self.addCleanup(setattr,S,"_done",False)
    def test_failed_write_does_not_consume_readiness(self):
        with patch.object(S,"_write",side_effect=[False,True]):
            self.assertFalse(S.ready())
            self.assertFalse(S._done)
            self.assertTrue(S.ready())
            self.assertTrue(S._done)
    def test_atomic_retry_on_temporary_file_lock(self):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"ready.json"
            replace=os.replace
            calls=[]
            def once(a,b):
                calls.append(1)
                if len(calls)==1: raise PermissionError("fixture")
                replace(a,b)
            with patch.dict(os.environ,{"CF_STARTUP_STATUS":str(dest)}),patch.object(S.os,"replace",side_effect=once):
                self.assertTrue(S.ready())
            self.assertTrue(json.loads(dest.read_text())["ready"])
            self.assertEqual(len(calls),2)

    def test_only_expected_window_process_relayed(self):
        with tempfile.TemporaryDirectory() as d:
            parent=Path(d)/"parent.json"
            child=Path(d)/"window.json"
            with patch.dict(os.environ,{"CF_STARTUP_STATUS":str(parent)}):
                child.write_text(json.dumps({"pid":42,"ready":True}))
                self.assertFalse(S.relay_window_status(child,43))
                self.assertFalse(parent.exists())
                self.assertTrue(S.relay_window_status(child,42))
                row=json.loads(parent.read_text())
                self.assertEqual(row["pid"],os.getpid())
                self.assertTrue(row["ready"])
    def test_real_spawned_window_status_relay(self):
        import subprocess
        import sys
        import time
        with tempfile.TemporaryDirectory() as d:
            parent=Path(d)/"parent.json"
            child=Path(d)/"window.json"
            code="import json,os,sys,time; from pathlib import Path; Path(sys.argv[1]).write_text(json.dumps({'pid':os.getpid(),'ready':True})); time.sleep(20)"
            proc=subprocess.Popen([sys.executable,"-I","-c",code,str(child)])
            try:
                deadline=time.monotonic()+8
                with patch.dict(os.environ,{"CF_STARTUP_STATUS":str(parent)}):
                    while time.monotonic()<deadline and not S.relay_window_status(child,proc.pid):
                        time.sleep(.05)
                    self.assertTrue(parent.exists())
                    self.assertTrue(json.loads(parent.read_text())["ready"])
                    self.assertNotEqual(proc.pid,json.loads(parent.read_text())["pid"])
            finally:
                proc.terminate()
                proc.wait(timeout=5)
