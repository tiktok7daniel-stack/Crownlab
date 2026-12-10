import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from rotate_release_passphrase import reencrypt

class RotatePassphraseTest(unittest.TestCase):
    def test_preserves_public_and_refuses_wrong_old_password(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            key=Ed25519PrivateKey.generate()
            old=b"old-ci-test-password"
            new=b"new-ci-test-password"
            private=root/"crownlab-release-private.pem"
            public=root/"crownlab-release-public.pem"
            original=key.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.BestAvailableEncryption(old))
            pub=key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
            private.write_bytes(original)
            public.write_bytes(pub)
            with self.assertRaises(ValueError):
                reencrypt(root,b"wrong",new)
            self.assertEqual(private.read_bytes(),original)
            reencrypt(root,old,new)
            self.assertEqual(public.read_bytes(),pub)
            with self.assertRaises(ValueError):
                s.load_pem_private_key(private.read_bytes(),password=old)
            restored=s.load_pem_private_key(private.read_bytes(),password=new)
            self.assertEqual(restored.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo),pub)
            self.assertEqual(sorted(p.name for p in root.iterdir()),sorted([private.name,public.name]))
