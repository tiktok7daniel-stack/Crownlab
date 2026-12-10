"""Provision a new owner update key without writing an unencrypted private key.

Run once on the owner's Windows account. The local backup uses an encrypted
PKCS#8 key and a Windows DPAPI-protected passphrase. GitHub receives the same
two values as encrypted environment secrets; only the public key is printed.
"""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import secrets
import subprocess

from cryptography.hazmat.primitives import serialization as s
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def protect(data):
    if os.name != "nt":
        raise RuntimeError("Windows DPAPI is required")
    src_buf = ctypes.create_string_buffer(data)
    src = Blob(len(data), ctypes.cast(src_buf, ctypes.POINTER(ctypes.c_ubyte)))
    dest = Blob()
    crypt = ctypes.windll.crypt32
    crypt.CryptProtectData.argtypes = [ctypes.POINTER(Blob), wintypes.LPCWSTR,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    crypt.CryptProtectData.restype = wintypes.BOOL
    if not crypt.CryptProtectData(ctypes.byref(src), "Crownlab release backup", None, None, None, 1, ctypes.byref(dest)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(dest.data, dest.size)
    finally:
        ctypes.windll.kernel32.LocalFree(dest.data)


def unprotect(data):
    if os.name != "nt":
        raise RuntimeError("Windows DPAPI is required")
    src_buf = ctypes.create_string_buffer(data)
    src = Blob(len(data), ctypes.cast(src_buf, ctypes.POINTER(ctypes.c_ubyte)))
    dest = Blob()
    crypt = ctypes.windll.crypt32
    crypt.CryptUnprotectData.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    crypt.CryptUnprotectData.restype = wintypes.BOOL
    if not crypt.CryptUnprotectData(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dest)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(dest.data, dest.size)
    finally:
        ctypes.windll.kernel32.LocalFree(dest.data)


def upload(name, value, repo, environment):
    result = subprocess.run(["gh", "secret", "set", name, "--repo", repo, "--env", environment],
        input=value, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode:
        raise RuntimeError("GitHub secret provisioning failed: " + name)


def provision(folder, repo, environment):
    folder = Path(folder).expanduser().resolve()
    if any((parent / ".git").exists() for parent in (folder, *folder.parents)):
        raise ValueError("Signing backup must be outside a Git worktree")
    folder.mkdir(mode=0o700, parents=False, exist_ok=False)
    key = Ed25519PrivateKey.generate()
    password = secrets.token_urlsafe(48).encode("ascii")
    private = key.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.BestAvailableEncryption(password))
    public = key.public_key().public_bytes(s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo)
    (folder / "crownlab-release-private.pem").write_bytes(private)
    (folder / "passphrase.dpapi").write_bytes(protect(password))
    (folder / "crownlab-release-public.pem").write_bytes(public)
    upload("CROWNLAB_UPDATE_PRIVATE_PEM", private, repo, environment)
    upload("CROWNLAB_UPDATE_PASSPHRASE", password, repo, environment)
    print("Public key SHA-256:", hashlib.sha256(public).hexdigest())
    print("Public key:", folder / "crownlab-release-public.pem")
    print("Encrypted local backup:", folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--repo", default="tiktok7daniel-stack/Crownlab")
    parser.add_argument("--environment", default="crownlab-release")
    args = parser.parse_args()
    provision(args.out, args.repo, args.environment)
