import hashlib
import tempfile
import unittest
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from royale.github_release_check import REPO
from royale.signed_setup_download import SETUP, MANIFEST, SIGNATURE, canonical, stage_download

class SignedDownloadTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
        self.tag="v8.1.0"
        self.base="v8.0.0-dev.2"
        self.exe=b"MZ test fixture only, not executable"
        self.digest=hashlib.sha256(self.exe).hexdigest()
        self.raw=canonical({"schema":1,"repository":REPO,"scope":"windows-installer","release":self.tag,
                            "asset":SETUP,"size":len(self.exe),"sha256":self.digest})
        self.blobs={1:self.exe,2:self.raw,3:self.key.sign(self.raw)}
        self.rows=[{"tag_name":self.tag,"draft":False,"prerelease":False,"assets":[
            {"id":1,"name":SETUP,"size":len(self.exe),"state":"uploaded","digest":"sha256:"+self.digest},
            {"id":2,"name":MANIFEST,"size":len(self.raw),"state":"uploaded"},
            {"id":3,"name":SIGNATURE,"size":64,"state":"uploaded"}]}]
        self.calls=[]

    def fetch(self,asset,path,size):
        self.calls.append(asset)
        Path(path).write_bytes(self.blobs[asset])

    def stage(self):
        return stage_download(self.base,self.tag,fetch=self.fetch,releases=lambda:self.rows,trust=self.pub,parent=self.root)

    def test_signed_download_order(self):
        p=self.stage()
        self.assertEqual(self.calls,[2,3,1])
        self.assertEqual((p/SETUP).read_bytes(),self.exe)

    def test_invalid_signature_no_binary(self):
        self.blobs[3]=b"x"*64
        with self.assertRaises(InvalidSignature):
            self.stage()
        self.assertEqual(self.calls,[2,3])
        self.assertEqual(list(self.root.iterdir()),[])

    def test_tampered_binary_cleanup(self):
        self.blobs[1]=b"MZ"+b"x"*(len(self.exe)-2)
        with self.assertRaises(ValueError):
            self.stage()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_unsigned_release_refused(self):
        self.rows[0]["assets"].pop()
        with self.assertRaises(ValueError):
            self.stage()
        self.assertEqual(self.calls,[])

    def test_digest_disagreement_before_binary(self):
        self.rows[0]["assets"][0]["digest"]="sha256:"+"a"*64
        with self.assertRaises(ValueError):
            self.stage()
        self.assertEqual(self.calls,[2,3])
        self.assertEqual(list(self.root.iterdir()),[])

    def test_no_downgrade(self):
        with self.assertRaises(ValueError):
            stage_download(self.tag,self.tag,fetch=self.fetch,releases=lambda:self.rows,trust=self.pub,parent=self.root)
        self.assertEqual(self.calls,[])
