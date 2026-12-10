import tempfile
import unittest
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from incremental_ui import build, snapshot
from signed_ui_update import sign_bundle,verify_bundle,download_bundle,stage_bundle,rehearse_signed_restart,MANIFEST,SIGNATURE,ARCHIVE
from royale.github_release_check import version_tuple,select_release

class SignedDelta(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.old=self.root/"old"
        self.new=self.root/"new"
        self.bundle=self.root/"bundle"
        for p in (self.old,self.new):
            p.mkdir()
        (self.old/"index.html").write_bytes(b"old")
        (self.old/"unused.js").write_bytes(b"remove")
        (self.new/"index.html").write_bytes(b"new")
        (self.new/"assets").mkdir()
        (self.new/"assets"/"new.js").write_bytes(b"new")
        archive=self.root/"delta.zip"
        build(self.old,self.new,archive)
        key=Ed25519PrivateKey.generate()
        priv=key.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.NoEncryption())
        self.pub=key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
        self.base="v8.0.0-dev.2"
        self.target="v8.1.0"
        sign_bundle(self.old,self.new,archive,self.base,self.target,priv,self.bundle)

    def test_encrypted_owner_key(self):
        key=Ed25519PrivateKey.generate()
        password=b"disposable-ci-test-only"
        priv=key.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.BestAvailableEncryption(password))
        pub=key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
        out=self.root/"encrypted"
        sign_bundle(self.old,self.new,self.root/"delta.zip",self.base,self.target,priv,out,password=password)
        verify_bundle(out,pub,self.base,self.target)
        with self.assertRaises((ValueError,TypeError)):
            sign_bundle(self.old,self.new,self.root/"delta.zip",self.base,self.target,priv,self.root/"wrong",password=b"wrong")
        self.assertFalse((self.root/"wrong").exists())

    def test_signed_stage(self):
        dest=self.root/"stage"
        stage_bundle(self.old,self.bundle,self.pub,self.base,self.target,dest)
        self.assertEqual(snapshot(dest),snapshot(self.new))
        self.assertTrue((self.old/"unused.js").exists())

    def test_tampered_signature(self):
        p=self.bundle/SIGNATURE
        p.write_bytes(b"x"*64)
        with self.assertRaises(InvalidSignature):
            verify_bundle(self.bundle,self.pub,self.base,self.target)

    def test_tampered_archive(self):
        p=self.bundle/ARCHIVE
        p.write_bytes(p.read_bytes()+b"x")
        with self.assertRaises(ValueError):
            verify_bundle(self.bundle,self.pub,self.base,self.target)

    def test_wrong_version(self):
        with self.assertRaises(ValueError):
            verify_bundle(self.bundle,self.pub,"v8.0.0-dev.1",self.target)

    def test_wrong_base_tree(self):
        (self.old/"index.html").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            stage_bundle(self.old,self.bundle,self.pub,self.base,self.target,self.root/"stage")

    def test_download_order_and_hash(self):
        seen=[]
        def fetch(tag,name,out,limit):
            seen.append(name)
            data=(self.bundle/name).read_bytes()
            self.assertLessEqual(len(data),limit)
            (out/name).write_bytes(data)
            return data
        download_bundle(self.base,self.target,self.pub,self.root/"download",fetch=fetch)
        self.assertEqual(seen,[MANIFEST,SIGNATURE,ARCHIVE])

    def test_reject_signature_before_archive_download(self):
        seen=[]
        def fetch(tag,name,out,limit):
            seen.append(name)
            data=b"z"*64 if name==SIGNATURE else (self.bundle/name).read_bytes()
            (out/name).write_bytes(data)
            return data
        with self.assertRaises(InvalidSignature):
            download_bundle(self.base,self.target,self.pub,self.root/"download",fetch=fetch)
        self.assertEqual(seen,[MANIFEST,SIGNATURE])

    def test_success_and_rollback(self):
        args=(self.old,self.bundle,self.pub,self.base,self.target)
        self.assertEqual(rehearse_signed_restart(*args,lambda p:snapshot(p)==snapshot(self.new)),"committed")
        self.assertEqual(rehearse_signed_restart(*args,lambda p:False),"rolled_back")
        self.assertTrue((self.old/"unused.js").exists())

    def test_professional_version_order(self):
        self.assertGreater(version_tuple("v8.1.0"),version_tuple("v8.0.0-dev.2"))
        self.assertGreater(version_tuple("v8.1.0"),version_tuple("v8.1.0-dev.99"))
        self.assertGreater(version_tuple("v8.1.10"),version_tuple("v8.1.2"))
        candidate={"tag_name":"v8.1.0","draft":False,"prerelease":False,"assets":[{"name":"Crownlab-Setup.exe","state":"uploaded","size":1000,"digest":"sha256:"+"a"*64}]}
        self.assertEqual(select_release([candidate],self.base)["release"],"v8.1.0")
