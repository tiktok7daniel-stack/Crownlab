"""Side-by-side release transaction for isolated, reviewed update tests.

The installed app is not overwritten. The activation marker is replaced only
after the new package passes its health callback. This is the transaction core,
not a production installer launcher. Never pass an unverified payload.
"""
import json
import os
import re
import secrets
from pathlib import Path
from royale.github_release_check import version_tuple

POINTER="crownlab-current.txt"
JOURNAL="crownlab-update-journal.json"
NAME=re.compile(r"v(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,8}))?-[0-9a-f]{16}")

def safe_child(root, name):
    # Compare canonical paths, including Windows short-name aliases.
    root=Path(root).resolve()
    if not isinstance(name,str) or not NAME.fullmatch(name):
        raise ValueError("Invalid version directory name")
    versions=root/"versions"
    target=versions/name
    if versions.is_symlink() or target.is_symlink():
        raise ValueError("Symbolic link in package path")
    if target.resolve().parent!=versions.resolve() or versions.resolve().parent!=root:
        raise ValueError("Package path escapes install root")
    return target

def atomic_write(path, data):
    tmp=path.with_name(path.name+"."+secrets.token_hex(8)+".tmp")
    try:
        with tmp.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp.exists():
            tmp.unlink()

def current(root):
    root=Path(root).resolve()
    p=root/POINTER
    if p.is_symlink():
        raise ValueError("Invalid activation pointer")
    if not p.exists():
        return None
    if not 1<=p.stat().st_size<=128:
        raise ValueError("Invalid activation pointer length")
    name=p.read_text(encoding="ascii").strip()
    if not safe_child(root,name).is_dir():
        raise ValueError("Activated package missing")
    return name

def metadata(path):
    p=path/"PACKAGE.json"
    if p.is_symlink() or not p.is_file() or p.stat().st_size>1024*1024:
        raise ValueError("Invalid package metadata")
    m=json.loads(p.read_text(encoding="utf-8-sig"))
    if not isinstance(m,dict) or not isinstance(m.get("release_tag"),str):
        raise ValueError("Invalid package metadata object or release identity")
    tag=m["release_tag"]
    version_tuple(tag)
    return tag

def validate_package(path, tag):
    if metadata(path)!=tag:
        raise ValueError("Staged package release identity mismatch")
    info=json.loads((path/"PACKAGE.json").read_text(encoding="utf-8-sig"))
    if info.get("distribution_build")=="fresh-source":
        manifest=path/"BUILD-MANIFEST.json"
        if manifest.is_symlink() or not manifest.is_file():
            raise ValueError("Fresh-source package requires BUILD-MANIFEST.json")
    for rel in ("Crownlab.exe","app/src/main.py","app/web/dist/index.html","runtime/python/pythonw.exe"):
        p=path/rel
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(path.resolve()):
            raise ValueError("Incomplete staged package: "+rel)

def journal(root, row):
    atomic_write(root/JOURNAL,json.dumps(row,sort_keys=True,separators=(",",":")).encode("ascii"))

def recover(root):
    """Report a previously interrupted transaction without deleting any package.

    If activation was already committed, the new marker remains authoritative.
    Otherwise the old marker remains authoritative. Never activate an incomplete
    candidate or remove it automatically.
    """
    root=Path(root).resolve()
    p=root/JOURNAL
    active=current(root)
    if not p.exists():
        return {"active":active,"state":"none"}
    if p.is_symlink() or p.stat().st_size>4096:
        raise ValueError("Invalid update journal")
    row=json.loads(p.read_text(encoding="ascii"))
    if set(row)!={"previous","candidate","target","phase"} or row["phase"] not in ("staging","health","committed","rolled_back"):
        raise ValueError("Invalid journal fields")
    safe_child(root,row["candidate"])
    if row["previous"] is not None:
        safe_child(root,row["previous"])
    version_tuple(row["target"])
    if active==row["candidate"]:
        validate_package(safe_child(root,active),row["target"])
        return {"active":active,"state":"committed"}
    if active!=row["previous"]:
        raise ValueError("Activation changed outside recorded transaction")
    return {"active":active,"state":"rolled_back"}

def apply_reviewed(root, installed, target, stage_verified, health):
    """Apply a reviewed package via injected stage and health callbacks.

    Caller must own an exclusive update lock and stop the old app before using
    this routine. Health must stop its failed child before returning false.
    """
    root=Path(root).resolve()
    if version_tuple(target)<=version_tuple(installed) or "-dev." in target:
        raise ValueError("Expected newer stable target")
    previous=current(root)
    active=root if previous is None else safe_child(root,previous)
    if metadata(active)!=installed:
        raise ValueError("Installed release changed")
    recover(root)
    versions=root/"versions"
    versions.mkdir(exist_ok=True)
    name=target+"-"+secrets.token_hex(8)
    dest=safe_child(root,name)
    if dest.exists():
        raise ValueError("Staging directory already exists")
    row={"previous":previous,"candidate":name,"target":target,"phase":"staging"}
    journal(root,row)
    try:
        stage_verified(dest)
        validate_package(dest,target)
        row["phase"]="health"
        journal(root,row)
        if health(dest) is not True:
            raise RuntimeError("New package did not report readiness")
        validate_package(dest,target)
        if current(root)!=previous:
            raise RuntimeError("Activation changed while staging")
        atomic_write(root/POINTER,(name+"\n").encode("ascii"))
    except Exception:
        if current(root)!=previous:
            raise
        row["phase"]="rolled_back"
        journal(root,row)
        return {"state":"rolled_back","active":previous}
    # A crash here leaves an activated, already-verified version. Recovery
    # derives committed state from the pointer rather than an incomplete log.
    row["phase"]="committed"
    journal(root,row)
    return {"state":"committed","active":name}
