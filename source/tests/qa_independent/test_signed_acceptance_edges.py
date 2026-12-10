"""Synthetic signatures and staged files only; no installer or network execution."""
import json
from pathlib import Path
import re
import tempfile
import unittest
from test_baseline_regressions import extract_function

SOURCE = Path(__file__).resolve().parents[2]
REPO = "tiktok7daniel-stack/Crownlab"
TAG = "v8.1.0"


class SignedAcceptanceEdges(unittest.TestCase):
    def setUp(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        self.key = Ed25519PrivateKey.generate()
        self.pem = self.key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        path = SOURCE / "src/royale/signed_setup_download.py"
        self.canonical = extract_function(path, "canonical", globals_={"json": json})
        self.identity = extract_function(path, "manifest_identity", globals_={
            "json": json, "re": re, "canonical": self.canonical, "REPO": REPO,
            "SETUP": "Crownlab-Setup.exe", "MAX_ASSET": 2 * 1024**3 - 1})
        self.row = {"schema": 1, "repository": REPO, "scope": "windows-installer",
                    "release": TAG, "asset": "Crownlab-Setup.exe", "size": 8, "sha256": "0" * 64}

    def verify(self, raw):
        return self.identity(raw, self.key.sign(raw), TAG, self.pem)

    def test_valid_signed_metadata(self):
        self.assertEqual(self.verify(self.canonical(self.row)), self.row)

    def test_signed_noncanonical_metadata_rejected(self):
        with self.assertRaises(ValueError):
            self.verify(json.dumps(self.row, indent=2).encode("ascii"))

    def test_signed_wrong_repository_rejected(self):
        with self.assertRaises(ValueError):
            self.verify(self.canonical(dict(self.row, repository="fixture/other")))

    def test_signed_boolean_size_rejected(self):
        with self.assertRaises(ValueError):
            self.verify(self.canonical(dict(self.row, size=True)))

    def test_staged_candidate_requires_build_manifest(self):
        # Release acceptance contract for the new fresh-source package, not the legacy preview.
        path = SOURCE / "src/royale/update_transaction.py"
        metadata = extract_function(path, "metadata", globals_={"json": json, "version_tuple": lambda tag: (8, 1, 0)})
        validate = extract_function(path, "validate_package", globals_={"metadata": metadata, "json": json})
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "PACKAGE.json").write_text(json.dumps({"release_tag": TAG, "version": "8.1.0", "commit": "a"*40, "distribution_build": "fresh-source"}), encoding="utf-8")
            for rel in ("Crownlab.exe", "app/src/main.py", "app/web/dist/index.html", "runtime/python/pythonw.exe", "runtime/python/python.exe"):
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                validate(root, TAG)


if __name__ == "__main__":
    unittest.main()
