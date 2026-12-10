"""Crownlab stable launcher supervisor. Production activation is explicitly gated.

The root bootstrap and its Python runtime remain unchanged. Candidate packages
are side-by-side, authenticated using the pinned owner key, and activated only
after actual startup readiness. The app must explicitly request an update.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path
from contextlib import contextmanager

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from royale.github_release_check import version_tuple
from royale.signed_setup_download import stage_download, manifest_identity, check_binary, SETUP, MANIFEST, SIGNATURE
from royale.release_trust import trusted_public_key
from royale.update_transaction import apply_reviewed, current, safe_child, metadata, atomic_write, recover

REQUEST="crownlab-update-request.json"
ROOT_ENV="CROWNLAB_UPDATE_ROOT"
TOKEN_ENV="CROWNLAB_UPDATE_TOKEN"
NO_WINDOW=getattr(subprocess,"CREATE_NO_WINDOW",0)

def active_path(root):
    name=current(root)
    return root if name is None else safe_child(root,name)

def enabled(info, package_path):
    try:
        if os.name!="nt" or info.get("auto_apply") is not True:
            return False
        root=Path(os.environ[ROOT_ENV]).resolve()
        token=os.environ[TOKEN_ENV]
        return len(token)==64 and active_path(root)==Path(package_path).resolve()
    except (OSError,ValueError,KeyError,TypeError):
        return False

def request_update(info, package_path, target):
    if not enabled(info,package_path):
        return {"error":"Automatic application is not enabled for this reviewed build."}
    installed=info.get("release_tag")
    try:
        if version_tuple(target)<=version_tuple(installed) or "-dev." in target:
            raise ValueError("A newer stable version is required")
        root=Path(os.environ[ROOT_ENV]).resolve()
        p=root/REQUEST
        if p.exists() or p.is_symlink():
            return {"error":"An update request is already pending."}
        row={"token":os.environ[TOKEN_ENV],"installed":installed,"target":target}
        atomic_write(p,json.dumps(row,sort_keys=True).encode("ascii"))
        return {"ok":True,"target":target}
    except (OSError,ValueError,KeyError,TypeError):
        return {"error":"Could not create a valid update request."}

def consume_request(root, token, installed):
    p=root/REQUEST
    if not p.exists():
        return None
    if p.is_symlink() or p.stat().st_size>4096:
        raise ValueError("Invalid request file")
    try:
        row=json.loads(p.read_text(encoding="ascii"))
        if not isinstance(row,dict) or set(row)!={"token","installed","target"}:
            return None
        if row["token"]!=token or row["installed"]!=installed:
            return None
        target=row["target"]
        if version_tuple(target)<=version_tuple(installed) or "-dev." in target:
            return None
        return target
    except (ValueError,TypeError,KeyError):
        return None
    finally:
        p.unlink()

@contextmanager
def exclusive(root):
    import msvcrt
    lock=root/"crownlab-launch.lock"
    if lock.is_symlink():
        raise ValueError("Invalid launcher lock")
    with lock.open("a+b") as f:
        f.seek(0,2)
        if f.tell()==0:
            f.write(b"0")
            f.flush()
        f.seek(0)
        try:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            raise RuntimeError("Crownlab is already running or updating") from None
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)

def log(root,message):
    try:
        with (root/"crownlab-update.log").open("a",encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S")+" "+message+"\n")
    except OSError:
        pass

def stop_child(proc):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)

def wait_ready(proc,status,timeout=180):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        if proc.poll() is not None:
            return False
        try:
            if status.is_file() and not status.is_symlink() and status.stat().st_size<=65536:
                row=json.loads(status.read_text(encoding="utf-8"))
                if isinstance(row,dict) and type(row.get("pid")) is int and row["pid"]==proc.pid:
                    if row.get("error"):
                        return False
                    if row.get("ready") is True:
                        time.sleep(1)
                        return proc.poll() is None
        except (OSError,ValueError,AttributeError):
            pass
        time.sleep(.1)
    return False

def launch_child(root, package, qt=False):
    token=secrets.token_hex(32)
    status=root/("crownlab-health-"+token+".json")
    python=package/"runtime/python/python.exe"
    main=package/"app/src/main.py"
    if not python.is_file() or not main.is_file():
        raise ValueError("Missing packaged executable or app")
    env=dict(os.environ)
    for k in ("QT_QPA_PLATFORM","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","PYTHONHOME","PYTHONPATH","CF_STARTUP_STATUS",ROOT_ENV,TOKEN_ENV,"CF_WEB"):
        env.pop(k,None)
    env.update(CF_UI="ultimate",CF_START_MAXIMIZED="1",CF_STARTUP_STATUS=str(status),
               CF_START_LOG=str(root/"crownlab-start.log"),**{ROOT_ENV:str(root),TOKEN_ENV:token})
    if qt:
        env["CF_WEB"]="0"
    log(root,"Starting candidate GUI")
    with (root/"crownlab-child-console.log").open("ab") as output:
        proc=subprocess.Popen([str(python),str(main),"--gui"],cwd=str(package/"app"),env=env,
                              stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,creationflags=NO_WINDOW)
    try:
        if not wait_ready(proc,status):
            log(root,"GUI readiness failed; child exit code: "+str(proc.poll()))
            try:
                row=json.loads(status.read_text(encoding="utf-8"))
                log(root,"Last startup stage: "+str(row.get("stage","unknown"))[:150])
                if row.get("error"):
                    log(root,"Child reported startup failure; see crownlab-child-console.log and crownlab-start.log")
            except (OSError,ValueError,AttributeError):
                log(root,"No readable GUI startup status")
            stop_child(proc)
            raise RuntimeError("Crownlab did not report startup readiness")
        log(root,"GUI readiness verified; pid="+str(proc.pid))
        return proc,token
    finally:
        if status.exists():
            status.unlink()

def stage_installer(folder,dest,target):
    raw=(folder/MANIFEST).read_bytes()
    sig=(folder/SIGNATURE).read_bytes()
    m=manifest_identity(raw,sig,target,trusted_public_key())
    setup=folder/SETUP
    check_binary(setup,m)
    if dest.exists():
        raise ValueError("Destination already exists")
    args=[str(setup),"/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART","/SP-","/CROWNLABSTAGE=1",
          "/DIR="+str(dest),"/LOG="+str(dest.parent/(dest.name+".install.log"))]
    result=subprocess.run(args,cwd=str(folder),stdin=subprocess.DEVNULL,timeout=1200,creationflags=NO_WINDOW)
    if result.returncode!=0:
        raise RuntimeError("Verified installer failed")

def update_cycle(root,installed,target,qt=False,download=stage_download,stage=stage_installer,launch=launch_child):
    folder=None
    new_child=None
    try:
        folder=download(installed,target,parent=root)
        def health(dest):
            nonlocal new_child
            try:
                new_child=launch(root,dest,qt)
                return True
            except (OSError,RuntimeError,ValueError,subprocess.SubprocessError):
                return False
        result=apply_reviewed(root,installed,target,lambda dest:stage(folder,dest,target),health)
        if result["state"]=="committed" and new_child is not None:
            log(root,"Activated "+target)
            return new_child
        log(root,"Update rolled back; previous package retained")
    except Exception as e:
        log(root,"Update failed: "+type(e).__name__)
        # A journal write can fail after a successful atomic activation.
        # If the new child is still alive and recovery confirms the target,
        # keep it rather than running two app instances.
        if new_child is not None:
            try:
                if recover(root)["state"]=="committed" and metadata(active_path(root))==target and new_child[0].poll() is None:
                    return new_child
            except (OSError,ValueError,RuntimeError):
                pass
    finally:
        if folder is not None:
            shutil.rmtree(folder,ignore_errors=True)
    if new_child is not None:
        stop_child(new_child[0])
    return launch(root,active_path(root),qt)

def supervise(root,qt=False):
    root=Path(root).resolve()
    log(root,"Supervisor starting; acquiring exclusive lock")
    with exclusive(root):
        log(root,"Exclusive lock acquired; checking activation pointer")
        recover(root)
        # Discard stale requests from a crashed previous launch, not its packages.
        p=root/REQUEST
        if p.exists() and not p.is_symlink():
            p.unlink()
        proc,token=launch_child(root,active_path(root),qt)
        while True:
            installed=metadata(active_path(root))
            code=proc.wait()
            log(root,"GUI exited; pid="+str(proc.pid)+"; code="+str(code))
            target=consume_request(root,token,installed)
            if code!=0 or target is None:
                return code
            info=json.loads((active_path(root)/"PACKAGE.json").read_text(encoding="utf-8-sig"))
            if info.get("auto_apply") is not True:
                return 0
            proc,token=update_cycle(root,installed,target,qt)

def main():
    root=Path(__file__).resolve().parents[3]
    if os.name!="nt":
        return 2
    try:
        if "--self-test" in sys.argv[1:]:
            with exclusive(root):
                recover(root)
                metadata(active_path(root))
                trusted_public_key()
            log(root,"Installed supervisor self-test passed")
            return 0
        return supervise(root,"--qt" in sys.argv[1:])
    except Exception as e:
        log(root,"Supervisor stopped: "+type(e).__name__)
        log(root,traceback.format_exc())
        return 1

if __name__=="__main__":
    raise SystemExit(main())
