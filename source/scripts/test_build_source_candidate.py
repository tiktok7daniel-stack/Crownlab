import tempfile
import unittest
from pathlib import Path
from build_source_candidate import MANIFEST, digest, inventory, safe_rel, verify, write_json, parse_lock, require_locked_versions

class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/"app").mkdir()
        (self.root/"app"/"main.py").write_text("fixture")
        self.expected={"schema":1,"files":inventory(self.root)}
        write_json(self.root/MANIFEST,self.expected)
    def test_exact_inventory(self):
        self.assertEqual(verify(self.root,self.expected),1)
        self.assertEqual(self.expected["files"][0]["sha256"],digest(self.root/"app/main.py"))
    def test_modified_file_fails(self):
        (self.root/"app/main.py").write_text("changed")
        with self.assertRaisesRegex(ValueError,"differs"): verify(self.root,self.expected)
    def test_missing_file_fails(self):
        (self.root/"app/main.py").unlink()
        with self.assertRaisesRegex(ValueError,"differs"): verify(self.root,self.expected)
    def test_extra_file_fails(self):
        (self.root/"old.py").write_text("stale")
        with self.assertRaisesRegex(ValueError,"differs"): verify(self.root,self.expected)
    def test_manifest_substitution_fails(self):
        write_json(self.root/MANIFEST,{"schema":1,"files":[]})
        with self.assertRaisesRegex(ValueError,"manifest differs"): verify(self.root,self.expected)
    def test_traversal_and_secrets_rejected(self):
        for name in ("../escape","/absolute","C:/file","a\\b"):
            with self.assertRaises(ValueError): safe_rel(name)
        (self.root/"passphrase.dpapi").write_text("fixture")
        with self.assertRaisesRegex(ValueError,"secret"): inventory(self.root)

    def test_hash_lock_versions_exact(self):
        lock=self.root/"lock.txt"
        lock.write_text("demo==1.2 --hash=sha256:"+"a"*64+"\n")
        expected=parse_lock(lock)
        require_locked_versions(expected,[{"name":"demo","version":"1.2"}])
        with self.assertRaisesRegex(ValueError,"differs"):
            require_locked_versions(expected,[{"name":"demo","version":"1.3"}])
        with self.assertRaisesRegex(ValueError,"differs"):
            require_locked_versions(expected,[{"name":"demo","version":"1.2"},{"name":"stale","version":"1"}])
    def test_reject_unhashed_and_duplicate(self):
        lock=self.root/"lock.txt"
        lock.write_text("demo==1.2\n")
        with self.assertRaisesRegex(ValueError,"Invalid"): parse_lock(lock)
        lock.write_text(("demo==1.2 --hash=sha256:"+"a"*64+"\n")*2)
        with self.assertRaisesRegex(ValueError,"Duplicate"): parse_lock(lock)
