import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from incremental_ui import build, snapshot
from rehearse_ui_update import rehearse

class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name)
        self.old=root/"old"
        self.new=root/"new"
        self.zip=root/"delta.zip"
        for p in (self.old,self.new):
            p.mkdir()
            (p/"index.html").write_bytes(b"page")
        (self.old/"old.js").write_bytes(b"old")
        (self.new/"new.js").write_bytes(b"new")
        build(self.old,self.new,self.zip)
        self.original=snapshot(self.old)
    def test_swap(self):
        self.assertEqual(rehearse(self.old,self.new,self.zip)["result"],"staged_and_swapped")
        self.assertEqual(snapshot(self.old),self.original)
    def test_health_failure_rolls_back(self):
        self.assertEqual(rehearse(self.old,self.new,self.zip,fail_health=True)["result"],"rolled_back")
        self.assertEqual(snapshot(self.old),self.original)
    def test_wrong_base(self):
        (self.old/"index.html").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            rehearse(self.old,self.new,self.zip)
    def test_tampering(self):
        with ZipFile(self.zip,"a") as z:
            z.writestr("../outside",b"bad")
        with self.assertRaises(ValueError):
            rehearse(self.old,self.new,self.zip)
    def test_changed_file_to_directory(self):
        root=Path(self.temp.name)
        (self.new/"new.js").unlink()
        (self.new/"old.js").mkdir()
        (self.new/"old.js"/"asset.js").write_bytes(b"new")
        z=root/"transition.zip"
        build(self.old,self.new,z)
        self.assertEqual(rehearse(self.old,self.new,z)["result"],"staged_and_swapped")
    def test_directory_to_file(self):
        root=Path(self.temp.name)
        (self.old/"old.js").unlink()
        (self.old/"old.js").mkdir()
        (self.old/"old.js"/"asset.js").write_bytes(b"old")
        (self.new/"old.js").write_bytes(b"new")
        z=root/"transition2.zip"
        build(self.old,self.new,z)
        self.assertEqual(rehearse(self.old,self.new,z)["result"],"staged_and_swapped")
