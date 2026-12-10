import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from incremental_ui import build, verify, safe_name, names_ok

class DeltaTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.old=self.root/"old"
        self.new=self.root/"new"
        self.archive=self.root/"delta.zip"
        for p in (self.old,self.new):
            p.mkdir()
            (p/"index.html").write_bytes(b"same")
        (self.old/"old.js").write_bytes(b"old")
        (self.new/"new.js").write_bytes(b"new")
    def test_changed_only(self):
        m=build(self.old,self.new,self.archive)
        self.assertEqual(list(m["changed"]),["new.js"])
        self.assertEqual(m["removed"],["old.js"])
        self.assertEqual(verify(self.old,self.new,self.archive),m)
        with ZipFile(self.archive) as z:
            self.assertEqual(set(z.namelist()),{"manifest.json","files/new.js"})
    def test_wrong_base(self):
        build(self.old,self.new,self.archive)
        (self.old/"index.html").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            verify(self.old,self.new,self.archive)
    def test_tampering(self):
        build(self.old,self.new,self.archive)
        with ZipFile(self.archive) as z:
            m=z.read("manifest.json")
        with ZipFile(self.archive,"w") as z:
            z.writestr("manifest.json",m)
            z.writestr("files/new.js",b"bad")
        with self.assertRaises(ValueError):
            verify(self.old,self.new,self.archive)
    def test_unexpected_entry(self):
        build(self.old,self.new,self.archive)
        with ZipFile(self.archive,"a") as z:
            z.writestr("../outside",b"bad")
        with self.assertRaises(ValueError):
            verify(self.old,self.new,self.archive)
    def test_path_rules(self):
        for p in ("../x","/x","C:/x","a\\b","a//b","CON.txt","a/..","a."):
            with self.subTest(p=p),self.assertRaises(ValueError):
                safe_name(p)
        with self.assertRaises(ValueError):
            names_ok(["A.js","a.js"])
        with self.assertRaises(ValueError):
            names_ok(["a","a/b.js"])
    def test_no_change(self):
        (self.new/"new.js").unlink()
        (self.new/"old.js").write_bytes(b"old")
        m=build(self.old,self.new,self.archive)
        self.assertEqual(m["changed"],{})
        self.assertEqual(m["removed"],[])
        self.assertEqual(m["base_sha256"],m["target_sha256"])
