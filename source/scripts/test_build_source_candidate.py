import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from build_source_candidate import MANIFEST, digest, inventory, safe_rel, verify, write_json, parse_lock, require_locked_versions, extract_tree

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

    def test_windows_reserved_and_invalid_paths(self):
        for name in ("NUL.txt", "dir/CON", "COM1.log", "aux.data", "LPT9.txt",
                     "dir/COM¹.txt", "CONIN$", "PRN .txt", "bad?.txt", "bad<.txt",
                     "bad\x00name", "dir/trailing.", "dir/trailing "):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_rel(name)
        for name in ("dir/console.txt", "COM10.log", "normal/auxiliary.py", "file-name.txt"):
            with self.subTest(name=name):
                self.assertEqual(safe_rel(name).as_posix(), name)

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

class SourceArchiveTests(unittest.TestCase):
    POINTER = (b"version https://git-lfs.github.com/spec/v1\n"
               b"oid sha256:" + b"a"*64 + b"\nsize 12\n")

    def archive_fixture(self, entries):
        def run(args, **kwargs):
            self.assertTrue(kwargs["check"])
            self.assertEqual(kwargs["env"]["GIT_LFS_SKIP_SMUDGE"], "1")
            self.assertEqual(kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")
            with tarfile.open(args[args.index("-o")+1], "w") as archive:
                for name, data in entries.items():
                    member = tarfile.TarInfo(name)
                    member.size = len(data)
                    archive.addfile(member, io.BytesIO(data))
        return run

    def test_excluded_lfs_media_does_not_block_source_archive(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/"app"
            entries = {"media/demo.mov": self.POINTER, "src/main.py": b"fixture"}
            with patch("build_source_candidate.subprocess.run", side_effect=self.archive_fixture(entries)):
                extract_tree(d, "HEAD:source", target, application=True)
            self.assertEqual((target/"src/main.py").read_bytes(), b"fixture")
            self.assertFalse((target/"media").exists())

    def test_required_lfs_pointer_still_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            entries = {"assets/required.mov": self.POINTER}
            with patch("build_source_candidate.subprocess.run", side_effect=self.archive_fixture(entries)):
                with self.assertRaisesRegex(ValueError, "Unresolved Git LFS pointer"):
                    extract_tree(d, "HEAD:source", Path(d)/"app", application=True)
