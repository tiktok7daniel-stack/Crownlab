import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from signed_setup import sign_setup, verify_setup

class SetupSignatureTest(unittest.TestCase):
    def test_encrypted_sign_verify_reject_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            setup=root/"Crownlab-Setup.exe"
            setup.write_bytes(b"MZ disposable fixture, not an installer")
            key=Ed25519PrivateKey.generate()
            password=b"ci-test-only-not-a-real-secret"
            priv=key.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.BestAvailableEncryption(password))
            pub=key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
            out=root/"signed"
            with self.assertRaises(ValueError):
                sign_setup(setup,"v8.1.0",priv,password,root/"bad",trust=b"wrong")
            sign_setup(setup,"v8.1.0",priv,password,out,trust=pub)
            self.assertEqual(verify_setup(setup,"v8.1.0",out,trust=pub)["release"],"v8.1.0")
            with self.assertRaises(ValueError):
                verify_setup(setup,"v8.2.0",out,trust=pub)
            setup.write_bytes(b"MZ changed")
            with self.assertRaises(ValueError):
                verify_setup(setup,"v8.1.0",out,trust=pub)
