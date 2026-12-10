"""Setup checks for the Setup page (Crownlab 8.0): is everything in place for Crownlab to play, on every emulator here.

Read-only. Nothing on the emulator or in the game is changed: the checks read process lists, the emulators' own
consoles (LDPlayer ldconsole, MuMu manager, BlueStacks config, through ``gui_server.emu_setup``), ``adb get-state``,
``getprop``, ``wm size`` / ``wm density``, ``pm list packages``, ``dumpsys package``, ``pidof`` and one screenshot.
No tap, no setting written, no game memory.

``run(account)`` -> {"steps": [six device steps], "devices": [every emulator copy], "chosen": the copy Play uses,
"installed": [emulators found], "checked_at"}. The page adds "Your deck" and "Readiness" from the app state it
already has (the chosen deck lives in the page, the model state in the pushed state).
"""
import base64
import os
import re
import subprocess
import time
from pathlib import Path

GAME = "com.supercell.clashroyale"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SIZE = (720, 1280, 240)                                       # the screen the vision is made for (portrait 9:16)
MIN_ANDROID = 7


def _out(cmd, timeout=10, binary=False):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW, text=not binary)
        return r.stdout if r.returncode == 0 else (b"" if binary else "")
    except (OSError, subprocess.SubprocessError):
        return b"" if binary else ""


def _chosen(app, account, rows):
    """The copy Play uses, by the same rule as the app (qt_ui.components.emulator_picker remembered / configured): the
    copy the account's settings link to in its Clash Royale emulator. None when the account has none."""
    from settings import emulator_links_for
    emulator = app.get("royale_emulator")
    index = str(emulator_links_for(app, True).get(account, "")) if account and emulator else ""
    pick = {"emulator": emulator, "index": index} if index else None
    if not pick:
        return None
    return next((r for r in rows if r["emulator"] == pick["emulator"] and str(r["index"]) == str(pick["index"])),
                None)


def png_size(data):
    """(width, height) of PNG bytes, or None."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def display_ok(w, h):
    """Portrait 9:16 (the vision's shape), any size from 540 wide."""
    return bool(w and h and w < h and w >= 540 and abs(h / w - 16 / 9) < 0.03)


def display_profile_ok(w, h, dpi):
    """Same configuration range as the display-apply contract."""
    return (type(w) is int and type(h) is int and type(dpi) is int
            and 540 <= w <= 2160 and w < h <= 3840
            and display_ok(w, h) and 120 <= dpi <= 640)


def parse_last_exit(text):
    """Newest recognizable exit record for the exact main package.

    Unknown or unsupported Android output is not proof of good health.
    Never retain descriptions, trace data or raw diagnostic logs.
    """
    reasons = {1: "Normal exit", 2: "Signal", 3: "Low memory", 4: "App crash",
               5: "Native crash", 6: "Not responding (ANR)",
               7: "Initialization failure", 10: "User requested", 16: "Package updated"}
    found = []
    for block in re.split(r"(?m)^\s*ApplicationExitInfo\s+#\d+:\s*", text)[1:]:
        process = re.search(r"\bprocess=([^\s,]+)", block)
        when = re.search(r"\btimestamp=(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d{1,3})?)", block)
        reason = re.search(r"(?<![A-Za-z])reason=(\d+)\b", block)
        if process and process[1] == GAME and when and reason:
            code = int(reason[1])
            found.append({"reason": reasons.get(code, "Other / unknown exit"),
                          "time": when[1], "code": code})
    return max(found, key=lambda row: row["time"], default=None)


def host_hypervisor():
    """Report Windows hypervisor presence, without changing host features."""
    if os.name != "nt":
        return None
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    if not exe.is_file():
        return None
    out = _out([str(exe), "-NoProfile", "-NonInteractive", "-Command",
                "(Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop).HypervisorPresent"], timeout=8)
    return True if out.strip().lower() == "true" else False if out.strip().lower() == "false" else None


def game_focused(shell):
    return any("mCurrentFocus=" in line and f" {GAME}/" in line
               for line in shell("dumpsys window").splitlines())


def probe(adb, addr, *, preview=False):
    """What one running copy answers: Android version, screen, game installed/version/open, a screenshot."""
    shell = lambda cmd, t=8: _out([adb, "-s", addr, "shell", cmd], t)
    row = {"android": shell("getprop ro.build.version.release").strip() or None}
    sizes = re.findall(r"(\d+)x(\d+)", shell("wm size"))
    row["size"] = list(map(int, sizes[-1])) if sizes else None
    dpi = re.findall(r"(\d+)", shell("wm density"))
    row["dpi"] = int(dpi[-1]) if dpi else None
    ram = re.search(r"^MemTotal:\s+(\d+)\s+kB", shell("cat /proc/meminfo"), re.M)
    row["ram_mb"] = round(int(ram.group(1)) / 1024) if ram else None
    row["abi"] = shell("getprop ro.product.cpu.abi").strip() or None
    packages = {line.strip() for line in shell("pm list packages").splitlines() if line.strip().startswith("package:")}
    row["royale"] = f"package:{GAME}" in packages
    row["game_package_status"] = "installed" if row["royale"] else "missing" if packages else "unknown"
    if row["royale"]:
        text = shell(f"dumpsys package {GAME}", 12)
        name = re.search(r"versionName=(\S+)", text)
        row["game_version"] = name.group(1) if name else None
        code = re.search(r"\bversionCode=(\d+)", text)
        updated = re.search(r"lastUpdateTime=([0-9: -]+)", text)
        row["game_version_code"] = int(code.group(1)) if code else None
        row["game_updated"] = updated.group(1).strip() if updated else None
        row["game_open"] = bool(re.fullmatch(r"\d+(?:\s+\d+)*", shell(f"pidof {GAME}").strip()))
        row["game_last_exit"] = parse_last_exit(shell(f"dumpsys activity exit-info {GAME}", 8))
        focus = shell("dumpsys window") if row["game_open"] else ""
        row["game_foreground"] = (game_focused(lambda _cmd: focus) if focus else None)
    else:
        row["game_version"], row["game_open"] = None, False
        row["game_version_code"], row["game_updated"] = None, None
        row["game_last_exit"], row["game_foreground"] = None, None
    focused = preview and row["game_open"] and row["game_foreground"] is True
    started = time.perf_counter()
    image = _out([adb, "-s", addr, "exec-out", "screencap", "-p"], 15, binary=True)
    shot = png_size(image)
    row["screenshot"] = {"ok": bool(shot), "size": list(shot) if shot else None,
                         "ms": round((time.perf_counter() - started) * 1000)}
    if focused and shot and display_ok(*shot) and list(shot) == row["size"] and game_focused(shell):
        row["preview"] = {"source": "ADB screenshot", "size": list(shot),
                          "url": "data:image/png;base64," + base64.b64encode(image).decode("ascii")}
    return row


def _step(key, title, state, summary, detail="", **extra):
    return {"key": key, "title": title, "state": state, "summary": summary, "detail": detail, **extra}


def run(account="", *, preview=False):
    import settings
    app = settings.load_app()

    from royale import mumu_setup_service as M
    from mumu_runtime import MuMuRuntime
    installed, rows, chosen, manager, manager_version = [], [], None, None, None
    discovery_error = ""
    try:
        inv=M.inventory(app,account)
        manager,manager_version=inv["manager"],inv["version"]
        rows,chosen=inv["devices"],inv["selected"]
        installed=[{"emulator":"mumu","name":"MuMu Player","copies":len(rows)}]
        if chosen is not None:
            runtime=MuMuRuntime(manager)
            chosen.update(M.inspect(runtime,chosen))
            if chosen.get("boot_ready") and chosen.get("adb")=="device":
                adb,addr=M.endpoint(runtime,chosen)
                if addr!=chosen.get("address"):
                    raise RuntimeError("Selected endpoint changed")
                chosen.update(probe(adb,addr,preview=preview))
                if M.endpoint(runtime,chosen)!=(adb,addr):
                    raise RuntimeError("ADB endpoint changed during checks")
        for row in rows:
            row["chosen"]=row is chosen
            row["ok"]=bool(row.get("boot_ready") and row["adb"]=="device" and display_ok(*(row.get("size") or (0,0))))
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
        discovery_error=str(e)
        if chosen is not None:
            chosen.update(adb=None,address=None,boot_ready=False,connection="Check failed",root_status="Not checked",android=None,size=None,dpi=None,ram_mb=None,abi=None,device_id=None,game_package_status="unknown",game_version=None,game_version_code=None,game_updated=None,game_last_exit=None,game_foreground=None,game_open=False,royale=False,screenshot=None,preview=None,ok=False)
        else:
            rows=[]
            installed=[]
    names = ", ".join(f"{i['name']} ({i['copies']} {'copy' if i['copies'] == 1 else 'copies'})" for i in installed)
    found = any(not item.get("error") for item in installed)
    steps = [_step("emulator", "MuMu Player", "pass" if found else "fail" if installed else "todo",
                   f"Found: {names}." if installed else discovery_error or "MuMu Player was not found on this PC.",
                   "This Setup checks MuMu Player only. Install MuMu, make a dedicated copy for Clash "
                   "Royale, then check again.")]
    live = chosen if chosen and chosen.get("boot_ready") and chosen["adb"] == "device" else None
    if not rows:
        dev = _step("device", "Dedicated emulator", "todo", "No emulator copy found.",
                    "Make a copy in your emulator, start it, then check again.")
    elif chosen is None:
        dev = _step("device", "Dedicated emulator", "todo", "No copy is chosen for play yet.",
                    "Choose the dedicated MuMu device, even if it is stopped.")
    elif live is None:
        dev = _step("device", "Dedicated emulator", "todo", f"{chosen['title']}: {chosen.get('connection', 'Not ready')}.",
                    "Start that copy in its emulator, then check again.")
    else:
        dev = _step("device", "Dedicated emulator", "pass", f"{chosen['name']} {chosen['title']} answers on ADB.",
                    f"Address {chosen['address']}.")
    steps.append(dev)

    def need(key, title):
        return _step(key, title, "wait", "Waiting for the emulator.", "This check runs on the copy chosen for play.")

    if live is None:
        steps += [need("android", "Android 12 or 15"), need("display", "Display and root"), need("game", "Clash Royale")]
    else:
        version = live.get("android")
        major = int(re.match(r"\d+", version).group()) if version and re.match(r"\d+", version) else None
        steps.append(_step("android", "Android 12 or 15", "pass" if major in (12, 15) else "fail",
                           f"Android {version}." if version else "Android version not read.",
                           "This setup profile requires Android 12 or 15; compatibility still needs validation."))
        w, h = live.get("size") or (None, None)
        good = display_profile_ok(w, h, live.get("dpi"))
        steps.append(_step("display", "Display and root", "pass" if good else "fail",
                           f"{w} × {h} · {live.get('dpi') or '–'} DPI." if w else "Screen size not read.",
                           "Portrait 9:16, like the phone game. Recommended: "
                           f"{SIZE[0]} × {SIZE[1]} at {SIZE[2]} DPI." + ("" if good else
                           " Use Apply display settings and verify the result.")))
        if live.get("game_package_status") == "unknown":
            steps.append(_step("game", "Clash Royale", "fail", "Package list could not be verified.",
                               "Check the selected emulator and its ADB connection, then retry."))
        elif not live.get("royale"):
            steps.append(_step("game", "Clash Royale", "todo", "Clash Royale is not installed on this copy.",
                               "Install it from Google Play inside the emulator and sign in yourself."))
        else:
            steps.append(_step("game", "Clash Royale", "pass" if live.get("game_open") and live.get("game_version") and live.get("game_version_code") else "todo",
                               f"Installed{', version ' + live['game_version'] if live.get('game_version') else ''}"
                               f"{' and open' if live.get('game_open') else ', not open'}.",
                               ("Open the game in the emulator and wait for the main screen." if not live.get("game_open") else
                                "Package version could not be read; check again." if not live.get("game_version") or not live.get("game_version_code") else
                                "Package metadata read. Runtime compatibility is not established by this check."),
                               version=live.get("game_version"), version_code=live.get("game_version_code")))

    # Observer helpers: screenshot capture (device-bound) + memory modules (host-side)
    try:
        from royale import memory_runtime
        caps = memory_runtime.capabilities()
        mods = caps.get("modules", {})
        ready_mods = sum(1 for v in mods.values() if v)
        total_mods = len(mods)
        n_helpers = len(caps.get("helpers", []))
        has_key = {"royalmind_memory_probe", "royalmind_combat_probe"}.issubset(set(caps.get("helpers", [])))
        mem_ok = total_mods > 0 and ready_mods == total_mods and has_key
        mem_part = f"{ready_mods}/{total_mods} modules · {n_helpers} helpers"
        if not has_key:
            mem_part += " · key helpers missing"
    except Exception:
        mem_ok = False
        mem_part = "memory check failed"
        ready_mods = total_mods = n_helpers = 0
        has_key = False

    if live is None:
        obs_state = "wait" if mem_ok else "fail"
        obs_sum = (f"Memory module files present ({mem_part}). Waiting for emulator screenshot." if mem_ok
                   else f"Memory incomplete ({mem_part}). Start the emulator to run all checks.")
        obs_detail = "Screenshot capture runs on the connected emulator; memory modules run on this PC."
    else:
        shot = live.get("screenshot") or {}
        same = shot.get("size") and live.get("size") and list(shot["size"]) == list(live["size"]) and display_ok(*shot["size"])
        screen_ok = bool(shot.get("ok") and same)
        obs_state = "pass" if screen_ok and mem_ok else "fail"
        screen_part = (f"Screenshot {shot.get('ms')} ms" if shot.get("ok") else "Screenshot failed")
        obs_sum = f"{screen_part} · {mem_part}."
        if shot.get("ok") and not same:
            obs_sum += " Size mismatch."
        obs_detail = ("Screenshot capture and bundled module files are checked; a live memory attachment is not verified here. "
                      "Portrait 9:16 display required for screenshot. "
                      "Memory modules run on this PC and are needed for memory observer mode.")
    steps.append(_step("observer", "Observer helpers", obs_state, obs_sum, obs_detail,
                       module_files_present=ready_mods, module_files_expected=total_mods,
                       helper_files_present=n_helpers, live_memory_verified=False))

    return {"steps": steps, "devices": rows, "installed": installed,
            "preview": chosen.pop("preview", None) if chosen else None,
            "chosen": {k: chosen[k] for k in ("emulator", "name", "index", "title")} if chosen else None,
            "checked_at": time.strftime("%H:%M:%S"), "manager":manager,"manager_version":manager_version,"discovery_error":discovery_error,
            "host_hypervisor":host_hypervisor()}
