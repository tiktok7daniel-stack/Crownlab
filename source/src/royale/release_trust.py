"""Pinned owner-provided Ed25519 public key for reviewed Crownlab updates.

Public verification material only. This module does not enable automatic
installation and does not trust keys shipped inside release assets.
"""
import hashlib

PUBLIC_KEY = "-----BEGIN PUBLIC KEY-----\nMCowBQYDK2VwAyEAYw0p23pBghZ9SkWdw1tH6GdZtWuIwHeTTSYgwwuu8yc=\n-----END PUBLIC KEY-----\n".encode("ascii")
PUBLIC_KEY_SHA256 = "0028ccae9b25ae2d15e0bdfdad2479bf720cb8526795604e10784317e70b67c2"

def trusted_public_key():
    if hashlib.sha256(PUBLIC_KEY).hexdigest() != PUBLIC_KEY_SHA256:
        raise RuntimeError("Pinned Crownlab key fingerprint mismatch")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if not isinstance(serialization.load_pem_public_key(PUBLIC_KEY), Ed25519PublicKey):
        raise RuntimeError("Pinned key is not Ed25519")
    return PUBLIC_KEY
