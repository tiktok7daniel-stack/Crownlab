"""Re-encrypt the existing Crownlab owner key locally, preserving its public identity.

No network, no GitHub credentials, no private key output. Run only on a trusted
owner PC. Keep the new password in a password manager and never paste it into chat.
"""
import getpass
import os
import secrets
import tempfile
from pathlib import Path
from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

def reencrypt(folder, old, new):
    folder=Path(folder)
    private=folder/"crownlab-release-private.pem"
    public=folder/"crownlab-release-public.pem"
    if folder.is_symlink() or private.is_symlink() or public.is_symlink():
        raise ValueError("Refusing symbolic links")
    if len(new)<16 or old==new:
        raise ValueError("Use a new passphrase of at least 16 characters")
    original=private.read_bytes()
    key=s.load_pem_private_key(original,password=old)
    if not isinstance(key,Ed25519PrivateKey):
        raise ValueError("Expected Ed25519 private key")
    pub=key.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)
    if s.load_pem_public_key(public.read_bytes()).public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)!=pub:
        raise ValueError("Private and public keys disagree")
    encrypted=key.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.BestAvailableEncryption(new))
    check=s.load_pem_private_key(encrypted,password=new)
    if check.public_key().public_bytes(s.Encoding.PEM,s.PublicFormat.SubjectPublicKeyInfo)!=pub:
        raise ValueError("Re-encryption verification failed")
    fd,name=tempfile.mkstemp(prefix=".crownlab-key-",dir=folder)
    tmp=Path(name)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(encrypted)
            f.flush()
            os.fsync(f.fileno())
        if private.read_bytes()!=original:
            raise ValueError("Key changed concurrently; refusing replacement")
        os.replace(tmp,private)
    finally:
        if tmp.exists():
            tmp.unlink()

def main():
    folder=Path.home()/"CrownlabSigning"
    old=getpass.getpass("Current passphrase (hidden): ").encode()
    new=secrets.token_urlsafe(32)
    print("Save this NEW passphrase in your password manager before continuing:")
    print(new,flush=True)
    if input("Type SAVED to continue, anything else to cancel: ")!="SAVED":
        raise SystemExit("Cancelled. Original key unchanged.")
    reencrypt(folder,old,new.encode())
    print("SUCCESS: private key re-encrypted; public key unchanged.")
    print("Do not share the new passphrase or private key.")

if __name__=="__main__":
    main()
