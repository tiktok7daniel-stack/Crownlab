"""Authenticated, bounded download of a signed full Crownlab installer.

Stages verified assets only. Does not launch installers, change installed
files, access game processes, or enable automatic application of updates.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from royale.github_release_check import (
    REPO, MAX_ASSET, NO_WINDOW, gh_path, list_releases,
    select_release, version_tuple,
)
from royale.release_trust import trusted_public_key

SETUP="Crownlab-Setup.exe"
MANIFEST="Crownlab-Setup.json"
SIGNATURE="Crownlab-Setup.sig"

def canonical(m):
    return json.dumps(m,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")

def manifest_identity(raw, signature, tag, pem):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if not 1<=len(raw)<=4096 or len(signature)!=64:
        raise ValueError("Invalid signed metadata size")
    key=serialization.load_pem_public_key(pem)
    if not isinstance(key,Ed25519PublicKey):
        raise ValueError("Expected Ed25519 public key")
    key.verify(signature,raw)
    m=json.loads(raw)
    if not isinstance(m,dict) or set(m)!={"schema","repository","scope","release","asset","size","sha256"} or canonical(m)!=raw:
        raise ValueError("Invalid canonical installer manifest")
    if type(m["schema"]) is not int or m["schema"]!=1 or m["repository"]!=REPO or m["scope"]!="windows-installer" or m["release"]!=tag or m["asset"]!=SETUP:
        raise ValueError("Installer identity mismatch")
    if type(m["size"]) is not int or not 2<=m["size"]<=MAX_ASSET or not isinstance(m["sha256"],str) or not re.fullmatch(r"[a-f0-9]{64}",m["sha256"]):
        raise ValueError("Invalid signed installer size or digest")
    return m

def candidate(releases, installed, target):
    if version_tuple(target)<=version_tuple(installed) or "-dev." in target:
        raise ValueError("Target must be a newer stable release")
    newest=select_release(releases,installed)
    if not newest or newest["release"]!=target:
        raise ValueError("Release changed; refresh discovery")
    rows=[r for r in releases if r.get("tag_name")==target and r.get("draft") is False]
    if len(rows)!=1:
        raise ValueError("Ambiguous release")
    assets=rows[0]["assets"]
    out={}
    for name in (SETUP,MANIFEST,SIGNATURE):
        matches=[a for a in assets if isinstance(a,dict) and a.get("name")==name]
        if len(matches)!=1:
            raise ValueError("Missing or duplicate signed release asset")
        a=matches[0]
        size=a.get("size")
        asset_id=a.get("id")
        limit={SETUP:MAX_ASSET,MANIFEST:4096,SIGNATURE:64}[name]
        if a.get("state")!="uploaded" or type(asset_id) is not int or asset_id<=0 or type(size) is not int or not 1<=size<=limit:
            raise ValueError("Invalid release asset")
        if name==SIGNATURE and size!=64:
            raise ValueError("Invalid signature size")
        out[name]=(asset_id,size)
    if len({a[0] for a in out.values()})!=3:
        raise ValueError("Duplicate asset identity")
    return out,newest

def fetch_asset(asset_id, path, size, timeout=600):
    """Use only the authenticated GitHub CLI in Program Files; bound disk writes."""
    if type(asset_id) is not int or asset_id<=0 or type(size) is not int or not 1<=size<=MAX_ASSET:
        raise ValueError("Invalid asset request")
    gh=gh_path()
    if gh is None:
        raise RuntimeError("GitHub CLI unavailable")
    env=dict(os.environ)
    for k in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_ENTERPRISE_TOKEN","GH_DEBUG","GH_REPO"):
        env.pop(k,None)
    env.update(GH_HOST="github.com",GH_PROMPT_DISABLED="1",GH_NO_UPDATE_NOTIFIER="1",
               GH_NO_EXTENSION_UPDATE_NOTIFIER="1",GIT_TERMINAL_PROMPT="0")
    count=0
    with Path(path).open("xb") as f:
        proc=subprocess.Popen([str(gh),"api","--hostname","github.com","-H","Accept: application/octet-stream",
                               f"repos/{REPO}/releases/assets/{asset_id}"],
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,
                              cwd=str(gh.parent),env=env,creationflags=NO_WINDOW)
        timer=threading.Timer(timeout,proc.kill)
        timer.daemon=True
        timer.start()
        try:
            while True:
                chunk=proc.stdout.read(1024*1024)
                if not chunk:
                    break
                count+=len(chunk)
                if count>size:
                    raise ValueError("Asset exceeds expected size")
                f.write(chunk)
            if proc.wait()!=0 or count!=size:
                raise RuntimeError("Incomplete authenticated release download")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdout.close()

def check_binary(path, m):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=m["size"]:
        raise ValueError("Installer size mismatch")
    h=hashlib.sha256()
    count=0
    with path.open("rb") as f:
        first=f.read(2)
        if first!=b"MZ":
            raise ValueError("Not a Windows executable")
        h.update(first)
        count=2
        for chunk in iter(lambda:f.read(1024*1024),b""):
            count+=len(chunk)
            if count>m["size"]:
                raise ValueError("Installer changed during verification")
            h.update(chunk)
    if count!=m["size"] or h.hexdigest()!=m["sha256"]:
        raise ValueError("Installer digest mismatch")

def stage_download(installed,target,fetch=fetch_asset,releases=list_releases,trust=None,parent=None):
    """Return a fresh verified staging directory; clean it on any failure."""
    pem=trusted_public_key() if trust is None else trust
    assets,expected=candidate(releases(),installed,target)
    root=Path(tempfile.mkdtemp(prefix="crownlab-verified-",dir=parent))
    try:
        for name in (MANIFEST,SIGNATURE):
            asset_id,size=assets[name]
            fetch(asset_id,root/name,size)
            if (root/name).is_symlink() or (root/name).stat().st_size!=size:
                raise ValueError("Metadata asset size changed")
        raw=(root/MANIFEST).read_bytes()
        sig=(root/SIGNATURE).read_bytes()
        m=manifest_identity(raw,sig,target,pem)
        if m["size"]!=expected["size"] or m["sha256"]!=expected["sha256"]:
            raise ValueError("Release metadata disagrees with signed installer")
        fetch(assets[SETUP][0],root/SETUP,m["size"])
        check_binary(root/SETUP,m)
        return root
    except BaseException:
        shutil.rmtree(root,ignore_errors=True)
        raise
