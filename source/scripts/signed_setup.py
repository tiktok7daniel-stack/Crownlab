"""Sign and verify a full Crownlab setup candidate; never execute an installer.

Sign on the owner's trusted PC after reviewing the build and rotating any
disclosed passphrase. Signatures are Ed25519 detached metadata, not Authenticode.
"""
import argparse
import getpass
import hashlib
import json
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from royale.github_release_check import REPO, version_tuple
from royale.release_trust import trusted_public_key

MAX_SETUP=2*1024**3-1
NAME="Crownlab-Setup.exe"

def metadata(setup, tag):
    version_tuple(tag)
    setup=Path(setup)
    if setup.name!=NAME or setup.is_symlink() or not setup.is_file():
        raise ValueError("Expected reviewed Crownlab-Setup.exe")
    size=setup.stat().st_size
    if not 2<=size<=MAX_SETUP:
        raise ValueError("Invalid installer size")
    h=hashlib.sha256()
    with setup.open("rb") as f:
        first=f.read(2)
        if first!=b"MZ":
            raise ValueError("Not a Windows executable")
        h.update(first)
        count=2
        for chunk in iter(lambda:f.read(1024*1024),b""):
            count+=len(chunk)
            if count>size:
                raise ValueError("Installer size changed")
            h.update(chunk)
    if count!=size:
        raise ValueError("Installer size changed")
    return {"schema":1,"repository":REPO,"scope":"windows-installer","release":tag,"asset":NAME,"size":size,"sha256":h.hexdigest()}

def canonical(m):
    return json.dumps(m,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")

def sign_setup(setup,tag,private_pem,password,out,trust=None):
    if trust is None:
        trust=trusted_public_key()
    key=serialization.load_pem_private_key(private_pem,password=password)
    if not isinstance(key,Ed25519PrivateKey):
        raise ValueError("Expected Ed25519 private key")
    pub=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
    if pub!=trust:
        raise ValueError("Private key does not match pinned owner key")
    raw=canonical(metadata(setup,tag))
    out=Path(out)
    out.mkdir()
    (out/"Crownlab-Setup.json").write_bytes(raw)
    (out/"Crownlab-Setup.sig").write_bytes(key.sign(raw))
    return raw

def verify_setup(setup,tag,folder,trust=None):
    if trust is None:
        trust=trusted_public_key()
    folder=Path(folder)
    rawpath=folder/"Crownlab-Setup.json"
    sigpath=folder/"Crownlab-Setup.sig"
    if not 1<=rawpath.stat().st_size<=4096 or sigpath.stat().st_size!=64:
        raise ValueError("Invalid signature or manifest length")
    raw=rawpath.read_bytes()
    sig=sigpath.read_bytes()
    if len(raw)>4096 or len(sig)!=64:
        raise ValueError("Invalid signature or manifest length")
    serialization.load_pem_public_key(trust).verify(sig,raw)
    if raw!=canonical(metadata(setup,tag)):
        raise ValueError("Installer version, size or digest mismatch")
    return json.loads(raw)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("sign","verify"))
    p.add_argument("--setup",type=Path,required=True)
    p.add_argument("--tag",required=True)
    p.add_argument("--folder",type=Path,required=True)
    p.add_argument("--key",type=Path)
    a=p.parse_args()
    if a.mode=="sign":
        if not a.key:
            p.error("--key required to sign")
        password=getpass.getpass("Local private-key passphrase: ").encode()
        sign_setup(a.setup,a.tag,a.key.read_bytes(),password,a.folder)
    print(verify_setup(a.setup,a.tag,a.folder))
if __name__=="__main__":
    main()
