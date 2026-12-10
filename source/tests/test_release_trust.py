import unittest
from royale.release_trust import trusted_public_key, PUBLIC_KEY_SHA256
import hashlib

class TrustRootTest(unittest.TestCase):
    def test_owner_key_fingerprint(self):
        self.assertEqual(hashlib.sha256(trusted_public_key()).hexdigest(), PUBLIC_KEY_SHA256)
