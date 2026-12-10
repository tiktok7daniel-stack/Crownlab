"""Generate a Crownlab Ed25519 release key locally. No network or upload.

Run on the repository owner's trusted PC, not in CI. The private key is
encrypted using a passphrase you enter locally. Never commit or share it.
The public key is safe to share and pin in a reviewed bootstrap.
"""
import argparse
import getpass
import hashlib
import os
from pathlib import Path
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path,help="New private directory outside the repository")
    a=parser.parse_args()
    path=a.out.expanduser().resolve()
    if any((p/".git").exists() for p in (path,*path.parents)):
        raise SystemExit("Key directory must be outside any Git worktree")
    first=getpass.getpass("New key passphrase (at least 16 characters): ")
    second=getpass.getpass("Repeat passphrase: ")
    if len(first)<16 or first!=second:
        raise SystemExit("Passphrase mismatch or too short; no key written")
    path.mkdir(mode=0o700,parents=False,exist_ok=False)
    key=Ed25519PrivateKey.generate()
    private=key.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.BestAvailableEncryption(first.encode("utf-8")))
    pub=key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
    fd=os.open(path/"crownlab-release-private.pem",os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(private)
    (path/"crownlab-release-public.pem").write_bytes(pub)
    print("Public key SHA-256:",hashlib.sha256(pub).hexdigest())
    print("Public key:",path/"crownlab-release-public.pem")
    print("Encrypted private key stays local. Never send or commit it.")

if __name__=="__main__":
    main()
