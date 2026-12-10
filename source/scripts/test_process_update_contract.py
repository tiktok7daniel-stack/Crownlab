import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from incremental_ui import build,snapshot
from signed_ui_update import sign_bundle
from test_process_update import exercise

class ProcessRestart(unittest.TestCase):
    def test_child_ready_and_child_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            old=root/"old";new=root/"new"
            old.mkdir();new.mkdir()
            (old/"index.html").write_bytes(b"old")
            (new/"index.html").write_bytes(b"new")
            archive=root/"delta.zip"
            build(old,new,archive)
            key=Ed25519PrivateKey.generate()
            priv=key.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.NoEncryption())
            pub=key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
            bundle=root/"bundle"
            sign_bundle(old,new,archive,"v8.0.0-dev.2","v8.1.0",priv,bundle)
            expected=snapshot(old)
            args=(old,bundle,pub,"v8.0.0-dev.2","v8.1.0")
            self.assertEqual(exercise(*args),"committed")
            self.assertEqual(exercise(*args,fail=True),"rolled_back")
            self.assertEqual(snapshot(old),expected)
