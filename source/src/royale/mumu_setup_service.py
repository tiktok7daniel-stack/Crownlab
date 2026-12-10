"""MuMu-only setup operations for a dedicated local Android test device.

Use the existing MuMuRuntime API and its dynamically reported loopback ADB
address. Never guess a port or switch to another VM. No game interaction,
memory observation, privileged commands, or root escalation in this service.
"""
import os
import re
import subprocess
import time
from pathlib import Path
from mumu_runtime import MuMuRuntime, find_manager, _manager_from, adb_address, external_env

NO_WINDOW=getattr(subprocess,"CREATE_NO_WINDOW",0)
DEFAULT_DISPLAY=(720,1280,240)

class DeviceIdentityError(RuntimeError):
    """A selected device was replaced or its identity changed; never retry on another device."""

def resolve_manager(configured=""):
    configured=str(configured or "").strip().strip('"')
    if configured:
        path=Path(configured).expanduser()
        if path.suffix.lower()==".exe" and path.name.casefold()!="mumumanager.exe":
            raise ValueError("Select MuMuManager.exe, not another executable")
        manager=_manager_from([path])
        if manager is None:
            raise ValueError("Saved MuMu path is invalid. Locate MuMu again.")
    else:
        manager=find_manager()
    if manager is None:
        raise ValueError("MuMu Player installation not found")
    manager=Path(manager).resolve(strict=True)
    if not manager.is_file() or manager.name.casefold()!="mumumanager.exe":
        raise ValueError("Invalid MuMu manager")
    if os.name=="nt" and str(manager).startswith("\\\\"):
        raise ValueError("Use a local MuMu installation")
    return manager

def file_version(manager):
    if os.name!="nt":
        return None
    shell=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        r=subprocess.run([str(shell),"-NoProfile","-NonInteractive","-Command",
            "[Diagnostics.FileVersionInfo]::GetVersionInfo($env:CROWNLAB_MUMU_FILE).ProductVersion"],
            env={**external_env(),"CROWNLAB_MUMU_FILE":str(manager)},capture_output=True,
            text=True,timeout=8,creationflags=NO_WINDOW)
        return r.stdout.strip()[:100] or None if r.returncode==0 else None
    except (OSError,subprocess.SubprocessError):
        return None

def list_rows(runtime):
    rows={}
    for info in runtime.instances():
        index=str(info.get("index",""))
        if not index.isdecimal():
            continue
        if index in rows:
            raise ValueError("MuMu returned duplicate instance identifiers")
        name=info.get("name")
        if not isinstance(name,str) or not name.strip():
            raise ValueError("MuMu did not report an instance name")
        rows[index]={"emulator":"mumu","name":"MuMu Player","index":index,"title":name,
                     "running":info.get("is_process_started") is True or info.get("is_process_started")==1,
                     "adb":None,"size":None,"royale":False,"game_open":False,"linked":False,
                     "android":None,"boot_ready":False,"root_status":"Not checked","address":None}
    return list(rows.values())

def same_manager(a,b):
    return os.path.normcase(str(Path(a).resolve()))==os.path.normcase(str(Path(b).resolve()))

def pin_for(app,account):
    pins=app.get("mumu_setup_devices") or {}
    return pins.get(account) if account and isinstance(pins,dict) else None

def selected_row(manager,rows,pin):
    if not isinstance(pin,dict) or set(pin)!={"manager","index","title"}:
        return None
    try:
        if not same_manager(manager,pin["manager"]):
            return None
    except (OSError,TypeError,ValueError):
        return None
    return next((r for r in rows if r["index"]==pin["index"] and r["title"]==pin["title"]),None)

def inventory(app,account="",runtime_factory=MuMuRuntime,version_reader=file_version):
    manager=resolve_manager(app.get("mumu_path"))
    runtime=runtime_factory(manager)
    rows=list_rows(runtime)
    selected=selected_row(manager,rows,pin_for(app,account))
    if app.get("royale_emulator")!="mumu":
        selected=None
    for row in rows:
        row["linked"]=row is selected
    return {"manager":str(manager),"version":version_reader(manager),"devices":rows,"selected":selected}

def checked_info(runtime,row):
    info=runtime.info(row["index"])
    if str(info.get("index",row["index"]))!=row["index"] or info.get("name")!=row["title"]:
        raise DeviceIdentityError("Dedicated device identity changed. Refresh and select again.")
    return info

def adb_run(adb,*args,timeout=8):
    result=subprocess.run([str(adb),*map(str,args)],capture_output=True,text=True,
                          timeout=timeout,creationflags=NO_WINDOW,env=external_env())
    if result.returncode:
        raise RuntimeError("ADB command failed: "+str(args[0]))
    return result.stdout.strip()

def endpoint(runtime,row):
    info=checked_info(runtime,row)
    address=adb_address(info)
    if not info.get("is_android_started") or not address:
        raise RuntimeError("Android has not reported a ready endpoint")
    adb=runtime.adb
    if not adb:
        raise RuntimeError("MuMu ADB executable not found")
    return adb,address

def inspect(runtime,row,run=adb_run):
    result=dict(row,boot_ready=False,adb=None,address=None,root_status="Not checked")
    info=checked_info(runtime,row)
    result["running"]=bool(info.get("is_process_started"))
    if not result["running"] or not info.get("is_android_started"):
        result["connection"]="Starting" if result["running"] else "Stopped"
        return result
    try:
        adb,address=endpoint(runtime,row)
        result["address"]=address
        run(adb,"connect",address)
        if endpoint(runtime,row)!=(adb,address):
            raise RuntimeError("ADB endpoint changed during connect")
        state=run(adb,"-s",address,"get-state")
        result["adb"]=state if state in ("device","offline","unauthorized") else None
        if state!="device":
            result["connection"]="ADB not ready"
            return result
        def shell(*args):
            if endpoint(runtime,row)!=(adb,address):
                raise RuntimeError("ADB endpoint changed during inspection")
            return run(adb,"-s",address,"shell",*args)
        result["boot_ready"]=shell("getprop","sys.boot_completed")=="1"
        result["android"]=shell("getprop","ro.build.version.release") or None
        result["device_id"]=shell("getprop","ro.serialno") or None
        # This verifies the actual ADB shell identity without invoking su,
        # enabling root, or asserting availability of any elevated capability.
        uid=shell("id","-u")
        result["root_status"]="Root shell (uid 0)" if uid=="0" else "Non-root shell" if uid.isdecimal() else "Unknown"
        if endpoint(runtime,row)!=(adb,address):
            raise RuntimeError("ADB endpoint changed during inspection")
        result["connection"]="Ready" if result["boot_ready"] else "Android starting"
    except DeviceIdentityError:
        raise
    except (OSError,RuntimeError,subprocess.SubprocessError):
        result.update(adb=None,address=None,boot_ready=False,android=None,device_id=None,connection="Waiting for ADB",root_status="Not checked")
    return result

def dedicated(app,account,runtime_factory=MuMuRuntime):
    manager=resolve_manager(app.get("mumu_path"))
    runtime=runtime_factory(manager)
    row=selected_row(manager,list_rows(runtime),pin_for(app,account))
    if row is None or app.get("royale_emulator")!="mumu":
        raise RuntimeError("Select a dedicated MuMu device first")
    return runtime,row

def open_device(app,account,timeout=120,runtime_factory=MuMuRuntime,run=adb_run):
    runtime,row=dedicated(app,account,runtime_factory)
    if not checked_info(runtime,row).get("is_process_started"):
        runtime.launch(row["index"])
    until=time.monotonic()+timeout
    last=None
    while time.monotonic()<until:
        try:
            last=inspect(runtime,row,run)
            if last["boot_ready"] and last["adb"]=="device":
                return last
        except DeviceIdentityError:
            raise
        except (OSError,RuntimeError,subprocess.SubprocessError):
            last={"connection":"Waiting for manager or ADB"}
        time.sleep(min(1,max(0,until-time.monotonic())))
    raise RuntimeError("Selected Android device did not become ready: "+str((last or {}).get("connection","timeout")))

def display_values(size,density):
    physical=re.search(r"Physical size:\s*(\d+)x(\d+)",size)
    override=re.search(r"Override size:\s*(\d+)x(\d+)",size)
    dp=re.search(r"Physical density:\s*(\d+)",density)
    do=re.search(r"Override density:\s*(\d+)",density)
    if not (override or physical) or not (do or dp):
        raise RuntimeError("Could not verify display settings")
    return (int((override or physical)[1]),int((override or physical)[2]),int((do or dp)[1])),bool(override),bool(do)

def validate_display(width,height,dpi):
    if any(type(x) is not int for x in (width,height,dpi)):
        raise ValueError("Width, height and DPI must be whole numbers")
    if not 540<=width<=2160 or not width<height<=3840 or abs(height/width-16/9)>=.03 or not 120<=dpi<=640:
        raise ValueError("Choose portrait 9:16 resolution and DPI 120–640")
    return width,height,dpi

def apply_display(app,account,width,height,dpi,runtime_factory=MuMuRuntime,run=adb_run):
    target=validate_display(width,height,dpi)
    runtime,row=dedicated(app,account,runtime_factory)
    state=inspect(runtime,row,run)
    if not state["boot_ready"] or state["adb"]!="device":
        raise RuntimeError("Dedicated Android device is not ready")
    adb,address=endpoint(runtime,row)
    if address!=state["address"]:
        raise RuntimeError("Endpoint changed. Refresh before changing display.")
    def shell(*args):
        # Re-read identity and endpoint before every write and read-back.
        if endpoint(runtime,row)!=(adb,address):
            raise RuntimeError("Dedicated endpoint changed")
        return run(adb,"-s",address,"shell",*args)
    old,had_size,had_dpi=display_values(shell("wm","size"),shell("wm","density"))
    if old==target:
        return {"ok":True,"display":list(old)}
    try:
        shell("wm","size",f"{width}x{height}")
        shell("wm","density",str(dpi))
        now,_,_=display_values(shell("wm","size"),shell("wm","density"))
        if now!=target:
            raise RuntimeError("Device did not report the requested display")
        return {"ok":True,"display":list(now)}
    except (OSError,RuntimeError,subprocess.SubprocessError) as exc:
        try:
            shell("wm","size",f"{old[0]}x{old[1]}" if had_size else "reset")
            shell("wm","density",str(old[2]) if had_dpi else "reset")
            if display_values(shell("wm","size"),shell("wm","density"))[0]!=old:
                raise RuntimeError("Rollback could not be verified")
        except (OSError,RuntimeError,subprocess.SubprocessError):
            raise RuntimeError("Display change failed and rollback could not be verified. Check MuMu settings.") from exc
        raise RuntimeError("Display change failed; previous values restored and verified.") from exc

def locate(path):
    manager=resolve_manager(path)
    rows=list_rows(MuMuRuntime(manager))
    return {"manager":str(manager),"version":file_version(manager),"devices":rows}

def auto_setup(app,account):
    """Continue safe setup on the explicitly selected local device; stop at manual steps.

    No installation of unknown executables, device creation, root changes, game
    actions or external helpers. Display changes require separate user confirmation.
    """
    try:
        inv=inventory(app,account)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
        return {"ok":False,"step":"emulator","message":str(e)}
    if inv["selected"] is None:
        return {"ok":False,"step":"device","message":"Choose your dedicated MuMu device first."}
    try:
        device=open_device(app,account)
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
        return {"ok":False,"step":"device","message":str(e)}
    version=device.get("android") or ""
    if not re.match(r"^(12|15)(?:\.|$)",version):
        return {"ok":False,"step":"android","message":"Use MuMu's official device manager to prepare Android 12 or 15."}
    return {"ok":True,"step":"display","message":"Android is ready. Review display settings and complete the remaining checks."}
