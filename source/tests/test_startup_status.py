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
