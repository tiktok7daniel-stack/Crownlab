import unittest
import hashlib
import tempfile
from pathlib import Path
from propose_windows_lock import propose
from unittest.mock import patch

def row(name):
    return {"metadata":{"name":name,"version":"1.2"},"download_info":{"url":"https://files.pythonhosted.org/packages/example.whl","archive_info":{"hashes":{"sha256":"a"*64}}}}

class ProposalTests(unittest.TestCase):
    def setUp(self):
        self.report={"install":[row(n) for n in ("pip","cryptography","PySide6","numpy","opencv-python")]}
    def test_proposed_lock(self):
        self.assertIn("pyside6==1.2 --hash=sha256:",propose(self.report))
    def test_missing_hash_rejected(self):
        self.report["install"][0]["download_info"]["archive_info"]={}
        with self.assertRaises(ValueError): propose(self.report)
    def test_non_pypi_rejected(self):
        self.report["install"][0]["download_info"]["url"]="https://example.com/example.whl"
        with self.assertRaises(ValueError): propose(self.report)
    def test_duplicates_rejected(self):
        self.report["install"].append(row("PySide6"))
        with self.assertRaises(ValueError): propose(self.report)

    def test_only_exact_allowlisted_local_wheel(self):
        with tempfile.TemporaryDirectory() as d:
            wheel=Path(d)/"pure_python_adb-0.3.0.dev0-py3-none-any.whl"
            wheel.write_bytes(b"fixture")
            self.report["install"].append({"metadata":{"name":"pure-python-adb","version":"0.3.0.dev0"},
                "download_info":{"url":wheel.as_uri(),"archive_info":{}}})
            with self.assertRaises(ValueError):
                propose(self.report)
            self.assertIn("pure-python-adb==0.3.0.dev0 --hash=sha256:"+hashlib.sha256(b"fixture").hexdigest(),
                          propose(self.report,d))
            self.report["install"][-1]["metadata"]["name"]="other"
            with self.assertRaises(ValueError):
                propose(self.report,d)

    def test_pinned_minitouch_wheel(self):
        with tempfile.TemporaryDirectory() as d:
            wheel=Path(d)/"pyminitouch-0.3.3-py3-none-any.whl"
            wheel.write_bytes(b"reviewed fixture")
            self.report["install"].append({"metadata":{"name":"pyminitouch","version":"0.3.3"},
                "download_info":{"url":wheel.as_uri(),"archive_info":{}}})
            with self.assertRaises(ValueError):
                propose(self.report,d)
            with patch("propose_windows_lock.MINITOUCH_SHA256",hashlib.sha256(b"reviewed fixture").hexdigest()):
                self.assertIn("pyminitouch==0.3.3",propose(self.report,d))
