"""Offline delta builder. UI dist only; no installation or signature trust."""
import argparse
import hashlib
import json
import re
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED

LIMIT = 32 * 1024**2
TOTAL = 128 * 1024**2
RESERVED = {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}

def safe_name(name):
    p=PurePosixPath(name)
    if not name or len(name)>240 or p.is_absolute() or p.as_posix()!=name or not p.parts:
        raise ValueError("Invalid path")
    for s in p.parts:
        if s in (".","..") or not re.fullmatch(r"[A-Za-z0-9._@+-]+",s) or s.endswith(".") or s.split(".")[0].upper() in RESERVED:
            raise ValueError("Unsafe path")
    return name

def names_ok(names):
    seen=set()
    for name in names:
        key=safe_name(name).casefold()
        if key in seen:
            raise ValueError("Duplicate path")
        seen.add(key)
    for name in seen:
        if any("/".join(name.split("/")[:i]) in seen for i in range(1,len(name.split("/")))):
            raise ValueError("File/directory collision")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":")).encode("ascii")

def snapshot(root):
    root=Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Invalid dist")
    files={}
    total=0
    for p in root.rglob("*"):
        if p.is_symlink():
            raise ValueError("Symlink")
        if p.is_dir():
            continue
        if not p.is_file() or p.stat().st_size>LIMIT or len(files)>=5000:
            raise ValueError("File limit")
        b=p.read_bytes()
        total+=len(b)
        if total>TOTAL or len(b)>LIMIT:
            raise ValueError("Size limit")
        files[safe_name(p.relative_to(root).as_posix())]={"size":len(b),"sha256":digest(b)}
    names_ok(files)
    if "index.html" not in files:
        raise ValueError("Missing index.html")
    return files

def plan(old,new):
    return {"schema":1,"scope":"app/web/dist","channel":"unsigned-review-only",
            "base_sha256":digest(canonical(old)),"target_sha256":digest(canonical(new)),
            "changed":{k:v for k,v in sorted(new.items()) if old.get(k)!=v},
            "removed":sorted(set(old)-set(new))}

def verify(old_dir,new_dir,archive):
    old,new=snapshot(old_dir),snapshot(new_dir)
    m=plan(old,new)
    with ZipFile(archive) as z:
        infos=z.infolist()
        names=[i.filename for i in infos]
        expected={"manifest.json",*("files/"+k for k in m["changed"])}
        if len(names)!=len(set(names)) or set(names)!=expected:
            raise ValueError("Unexpected entries")
        if any(i.file_size>LIMIT or i.is_dir() for i in infos) or sum(i.file_size for i in infos)>TOTAL+LIMIT:
            raise ValueError("Archive size limit")
        if z.read("manifest.json")!=canonical(m):
            raise ValueError("Manifest mismatch")
        restored=dict(old)
        for k in m["removed"]:
            del restored[k]
        for k,v in m["changed"].items():
            b=z.read("files/"+k)
            if len(b)!=v["size"] or digest(b)!=v["sha256"]:
                raise ValueError("Payload mismatch")
            restored[k]=v
        if restored!=new:
            raise ValueError("Target mismatch")
    return m

def build(old_dir,new_dir,archive):
    m=plan(snapshot(old_dir),snapshot(new_dir))
    archive=Path(archive)
    if any(archive.resolve().is_relative_to(Path(p).resolve()) for p in (old_dir,new_dir)):
        raise ValueError("Output must be outside dist")
    with ZipFile(archive,"x",ZIP_DEFLATED) as z:
        z.writestr("manifest.json",canonical(m))
        for name,info in m["changed"].items():
            b=(Path(new_dir)/name).read_bytes()
            if len(b)!=info["size"] or digest(b)!=info["sha256"]:
                raise ValueError("Target changed during build")
            z.writestr("files/"+name,b)
    return verify(old_dir,new_dir,archive)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("old_dist","new_dist","archive"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    m=build(a.old_dist,a.new_dist,a.archive)
    print(json.dumps({"changed":len(m["changed"]),"removed":len(m["removed"]),"bytes":a.archive.stat().st_size}))
