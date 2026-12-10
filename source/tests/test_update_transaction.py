import json
import tempfile
import unittest
from pathlib import Path
from royale.update_transaction import apply_reviewed, current, recover, JOURNAL, POINTER

BASE="v8.1.0"
TARGET="v8.2.0"

def package(path, tag):
    path.mkdir(parents=True,exist_ok=True)
    (path/"PACKAGE.json").write_text(json.dumps({"release_tag":tag}),encoding="utf-8")
    for rel in ("Crownlab.exe","app/src/main.py","app/web/dist/index.html","runtime/python/pythonw.exe"):
        p=path/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b"fixture only")

class SideBySideTransaction(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        package(self.root,BASE)
        (self.root/"local-settings.json").write_text("preserve")

    def test_commit_and_recover(self):
        result=apply_reviewed(self.root,BASE,TARGET,lambda p:package(p,TARGET),lambda p:True)
        self.assertEqual(result["state"],"committed")
        self.assertEqual(current(self.root),result["active"])
        self.assertEqual(recover(self.root)["state"],"committed")
        # A four-part build number is used by automatic main releases.
        result2=apply_reviewed(self.root,TARGET,"v8.2.2.1",lambda p:package(p,"v8.2.2.1"),lambda p:True)
        self.assertEqual(result2["state"],"committed")
        self.assertEqual(current(self.root),result2["active"])
        self.assertEqual((self.root/"local-settings.json").read_text(),"preserve")
        self.assertTrue((self.root/"Crownlab.exe").is_file())
        row=json.loads((self.root/JOURNAL).read_text())
        row["phase"]="health"
        (self.root/JOURNAL).write_text(json.dumps(row))
        self.assertEqual(recover(self.root)["state"],"committed")

    def test_health_failure_retains_original(self):
        result=apply_reviewed(self.root,BASE,TARGET,lambda p:package(p,TARGET),lambda p:False)
        self.assertEqual(result["state"],"rolled_back")
        self.assertIsNone(current(self.root))
        self.assertEqual(recover(self.root)["state"],"rolled_back")
        self.assertEqual((self.root/"local-settings.json").read_text(),"preserve")

    def test_wrong_version_and_partial_stage_fail_closed(self):
        self.assertEqual(apply_reviewed(self.root,BASE,TARGET,lambda p:package(p,BASE),lambda p:True)["state"],"rolled_back")
        def broken(p):
            p.mkdir()
            raise OSError("fixture disk failure")
        self.assertEqual(apply_reviewed(self.root,BASE,TARGET,broken,lambda p:True)["state"],"rolled_back")
        self.assertFalse((self.root/POINTER).exists())

    def test_interrupted_stage_does_not_activate(self):
        name=TARGET+"-"+"a"*16
        (self.root/"versions"/name).mkdir(parents=True)
        (self.root/JOURNAL).write_text(json.dumps({"previous":None,"candidate":name,"target":TARGET,"phase":"staging"}))
        self.assertEqual(recover(self.root),{"active":None,"state":"rolled_back"})

    def test_downgrade_and_pointer_escape_refused(self):
        with self.assertRaises(ValueError):
            apply_reviewed(self.root,BASE,"v8.0.0",lambda p:None,lambda p:True)
        (self.root/POINTER).write_text("../outside")
        with self.assertRaises(ValueError):
            current(self.root)
