import unittest
from propose_windows_lock import propose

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
