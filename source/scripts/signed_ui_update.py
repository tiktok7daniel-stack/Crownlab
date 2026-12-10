"""Crownlab signed UI delta: explicit trust root, fixed asset names, no auto-execution.

This is a release engineering utility. A real bootstrap must provision the
public key out of band and package this code and its crypto dependency.
Never trust a public key delivered alongside an update.
"""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from incremental_ui import LIMIT, TOTAL, canonical, digest, snapshot, names_ok, safe_name
from royale.github_release_check import REPO, version_tuple, gh_path, NO_WINDOW

MANIFEST = "Crownlab-UI-update.json"
SIGNATURE = "Crownlab-UI-update.sig"
ARCHIVE = "Crownlab-UI-update.zip"
MAX_MANIFEST = 1024**2
MAX_ARCHIVE = TOTAL + MAX_MANIFEST
HEX = re.compile(r"[0-9a-f]{64}")
FIELDS = {"schema","repository","scope","base_version","target_version","archive_size","archive_sha256","base_sha256","target_sha256"}

def checked_file(p, limit):
    p = Path(p)
    if p.is_symlink() or not p.is_file() or not 1 <= p.stat().st_size <= limit:
        raise ValueError("Invalid asset size or type")
    b = p.read_bytes()
    if not 1 <= len(b) <= limit:
        raise ValueError("Asset size changed")
    return b

def parse_canonical(b):
    value = json.loads(b)
    if not isinstance(value, dict) or canonical(value) != b:
        raise ValueError("Noncanonical manifest")
    return value

def public_key(pem):
    k = serialization.load_pem_public_key(pem)
    if not isinstance(k, Ed25519PublicKey):
        raise ValueError("Expected an Ed25519 public key")
    return k

def signed_metadata(raw, sig, trusted_pem, installed, target):
    if len(raw) > MAX_MANIFEST or len(sig) != 64:
        raise ValueError("Invalid manifest or signature length")
    public_key(trusted_pem).verify(sig, raw)
    m = parse_canonical(raw)
    if set(m) != FIELDS or type(m["schema"]) is not int or m["schema"] != 1 or m["repository"] != REPO or m["scope"] != "app/web/dist":
        raise ValueError("Wrong update scope")
    if m["base_version"] != installed or m["target_version"] != target or version_tuple(target) <= version_tuple(installed):
        raise ValueError("Wrong version or downgrade")
    if type(m["archive_size"]) is not int or not 1 <= m["archive_size"] <= MAX_ARCHIVE:
        raise ValueError("Invalid archive length")
    for field in ("archive_sha256","base_sha256","target_sha256"):
        if not isinstance(m[field],str) or not HEX.fullmatch(m[field]):
            raise ValueError("Invalid digest")
    return m

def sign_bundle(old_dir, new_dir, archive, installed, target, private_key, output, password=None):
    """Sign only a delta already verified against independently reviewed trees."""
    from incremental_ui import verify
    if version_tuple(target) <= version_tuple(installed):
        raise ValueError("Target must be newer")
    verified = verify(old_dir, new_dir, archive)
    blob = checked_file(archive, MAX_ARCHIVE)
    m = {"schema":1,"repository":REPO,"scope":"app/web/dist","base_version":installed,"target_version":target,
         "archive_size":len(blob),"archive_sha256":digest(blob),"base_sha256":verified["base_sha256"],
         "target_sha256":verified["target_sha256"]}
    k = serialization.load_pem_private_key(private_key, password=password)
    if not isinstance(k, Ed25519PrivateKey):
        raise ValueError("Expected an Ed25519 private key")
    output = Path(output)
    output.mkdir()
    raw = canonical(m)
    (output/MANIFEST).write_bytes(raw)
    (output/SIGNATURE).write_bytes(k.sign(raw))
    (output/ARCHIVE).write_bytes(blob)
    return m

def verify_bundle(folder, trusted_pem, installed, target):
    folder = Path(folder)
    m = signed_metadata(checked_file(folder/MANIFEST,MAX_MANIFEST),checked_file(folder/SIGNATURE,64),
                        trusted_pem,installed,target)
    blob = checked_file(folder/ARCHIVE,MAX_ARCHIVE)
    if len(blob) != m["archive_size"] or digest(blob) != m["archive_sha256"]:
        raise ValueError("Archive authentication failed")
    return m, blob

def fetch_one(tag, asset, output, limit):
    if asset not in (MANIFEST,SIGNATURE,ARCHIVE):
        raise ValueError("Unknown asset")
    version_tuple(tag)
    gh = gh_path()
    if gh is None:
        raise RuntimeError("GitHub CLI not found in Program Files")
    env = dict(os.environ)
    for k in ("GH_TOKEN","GITHUB_TOKEN","GH_ENTERPRISE_TOKEN","GITHUB_ENTERPRISE_TOKEN","GH_DEBUG"):
        env.pop(k,None)
    env.update(GH_HOST="github.com",GH_PROMPT_DISABLED="1",GH_NO_UPDATE_NOTIFIER="1",
               GH_NO_EXTENSION_UPDATE_NOTIFIER="1",GIT_TERMINAL_PROMPT="0")
    result = subprocess.run([str(gh),"release","download",tag,"--repo",REPO,
                             "--pattern",asset,"--dir",str(Path(output).resolve())],
                            cwd=str(gh.parent),env=env,capture_output=True,timeout=120,
                            creationflags=NO_WINDOW)
    if result.returncode:
        raise RuntimeError("Authenticated release download failed")
    return checked_file(Path(output)/asset,limit)

def download_bundle(installed,target,trusted_pem,output,fetch=fetch_one):
    """Download only to a new directory. Authenticate manifest before archive."""
    version_tuple(installed)
    version_tuple(target)
    output=Path(output)
    output.mkdir()
    raw=fetch(target,MANIFEST,output,MAX_MANIFEST)
    sig=fetch(target,SIGNATURE,output,64)
    m=signed_metadata(raw,sig,trusted_pem,installed,target)
    blob=fetch(target,ARCHIVE,output,m["archive_size"])
    if len(blob)!=m["archive_size"] or digest(blob)!=m["archive_sha256"]:
        raise ValueError("Downloaded archive authentication failed")
    return verify_bundle(output,trusted_pem,installed,target)[0]

def stage_bundle(old_dir,folder,trusted_pem,installed,target,staged):
    """Construct the authenticated new UI in a fresh directory, no app execution."""
    from io import BytesIO
    m,blob=verify_bundle(folder,trusted_pem,installed,target)
    old=Path(old_dir)
    before=snapshot(old)
    if digest(canonical(before))!=m["base_sha256"]:
        raise ValueError("Installed UI does not match signed base")
    with ZipFile(BytesIO(blob)) as z:
        infos=z.infolist()
        names=[i.filename for i in infos]
        if len(infos)>5001 or len(names)!=len(set(names)) or any(i.is_dir() or i.file_size>LIMIT for i in infos) or sum(i.file_size for i in infos)>TOTAL+LIMIT:
            raise ValueError("Unsafe ZIP")
        delta=parse_canonical(z.read("manifest.json"))
        if set(delta)!={"schema","scope","channel","base_sha256","target_sha256","changed","removed"} or delta["schema"]!=1 or delta["scope"]!=m["scope"] or delta["base_sha256"]!=m["base_sha256"] or delta["target_sha256"]!=m["target_sha256"]:
            raise ValueError("Delta identity mismatch")
        changed,removed=delta["changed"],delta["removed"]
        if not isinstance(changed,dict) or not isinstance(removed,list) or any(not isinstance(n,str) for n in removed):
            raise ValueError("Invalid file lists")
        names_ok(changed)
        names_ok(removed)
        if set(changed)&set(removed) or not set(removed)<=set(before):
            raise ValueError("Invalid removal")
        if set(names)!={"manifest.json",*("files/"+n for n in changed)}:
            raise ValueError("Unexpected ZIP paths")
        after=dict(before)
        for n in removed:
            del after[n]
        for n,info in changed.items():
            safe_name(n)
            if not isinstance(info,dict) or set(info)!={"size","sha256"} or type(info["size"]) is not int or not 0<=info["size"]<=LIMIT or not isinstance(info["sha256"],str) or not HEX.fullmatch(info["sha256"]):
                raise ValueError("Invalid file record")
            after[n]=info
        names_ok(after)
        if "index.html" not in after or len(after)>5000 or sum(i["size"] for i in after.values())>TOTAL or digest(canonical(after))!=m["target_sha256"]:
            raise ValueError("Target verification failed")
        staged=Path(staged)
        if staged.resolve().is_relative_to(old.resolve()) or old.resolve().is_relative_to(staged.resolve()):
            raise ValueError("Staging must be independent of installed UI")
        staged.mkdir()
        for name,info in sorted(after.items()):
            data=z.read("files/"+name) if name in changed else (old/name).read_bytes()
            if len(data)!=info["size"] or digest(data)!=info["sha256"]:
                raise ValueError("Staged file hash mismatch")
            dest=staged/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
        if snapshot(staged)!=after:
            raise ValueError("Staged UI verification failed")
    return m

def rehearse_signed_restart(old_dir,folder,trusted_pem,installed,target,restart_and_health):
    """Exercise signed swap and restart/health callback in a disposable copy.

    Deliberately never starts the installed application or writes its files.
    Production needs exclusive app shutdown, durable journal and a real launcher
    health handshake before enabling this transaction on an installed tree.
    """
    import shutil
    with tempfile.TemporaryDirectory(prefix="crownlab-signed-rehearsal-") as work:
        root=Path(work)
        active=root/"active"
        backup=root/"backup"
        staged=root/"staged"
        old_map=snapshot(old_dir)
        shutil.copytree(old_dir,active)
        m=stage_bundle(active,folder,trusted_pem,installed,target,staged)
        active.rename(backup)
        try:
            staged.rename(active)
            if not restart_and_health(active):
                raise RuntimeError("Restart or health check failed")
            if digest(canonical(snapshot(active)))!=m["target_sha256"]:
                raise ValueError("Target changed during restart")
        except Exception:
            if active.exists():
                shutil.rmtree(active)
            backup.rename(active)
            if snapshot(active)!=old_map:
                raise RuntimeError("Rollback failed")
            return "rolled_back"
        return "committed"
