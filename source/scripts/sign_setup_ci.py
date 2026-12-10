"""Sign a reviewed installer with the Crownlab environment secrets.

The private key and passphrase are read only from process environment. Nothing
secret is written to the workspace or printed in CI logs.
"""
import argparse
import os
from pathlib import Path
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from royale.release_trust import trusted_public_key
from signed_setup import sign_setup, verify_setup


def key_material():
    private = os.environ.get("CROWNLAB_UPDATE_PRIVATE_PEM", "").replace("\\n", "\n").encode("ascii")
    password = os.environ.get("CROWNLAB_UPDATE_PASSPHRASE", "").encode("ascii")
    if not private or not password:
        raise ValueError("Crownlab signing environment is incomplete")
    key = s.load_pem_private_key(private, password=password)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Expected an Ed25519 signing key")
    public = key.public_key().public_bytes(s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo)
    if public != trusted_public_key():
        raise ValueError("Signing key does not match packaged trust root")
    return private, password


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-key", action="store_true")
    p.add_argument("--setup", type=Path)
    p.add_argument("--tag")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    private, password = key_material()
    if args.check_key:
        print("Crownlab signing key matches the pinned public key")
        return
    if not args.setup or not args.tag or not args.out:
        p.error("--setup, --tag and --out are required")
    sign_setup(args.setup, args.tag, private, password, args.out)
    verify_setup(args.setup, args.tag, args.out)
    print("Installer signature verified for", args.tag)


if __name__ == "__main__":
    main()
