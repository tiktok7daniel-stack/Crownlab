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
import re
import subprocess
import time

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
    else:
        row["game_version"], row["game_open"] = None, False
        row["game_version_code"], row["game_updated"] = None, None
    focused = preview and row["game_open"] and game_focused(shell)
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
    from gui_server import emu_setup as E
    app = settings.load_app()

    installed = []
    for emu in ("mumu",):
        try:
            console, copies = E.copies({**app, "emulator": emu})
        except Exception as e:                      # an emulator's console that does not answer: said, not hidden
            installed.append({"emulator": emu, "name": E.EMULATOR_NAMES[emu], "copies": 0, "error": str(e)})
            continue
        if console or copies:
            installed.append({"emulator": emu, "name": E.EMULATOR_NAMES[emu], "copies": len(copies)})
    rows = E.detect_all(app, account or None, emulators=("mumu",)) if any(i["copies"] for i in installed) else []
    chosen = _chosen(app, account, rows)
    adbs = {}
    for row in rows:
        if row["adb"] == "device":
            profile = {**app, "emulator": row["emulator"]}
            if row["emulator"] not in adbs:
                console, _ = E.copies(profile)
                adbs[row["emulator"]] = E.adb_exe(profile, console)
            row.update(probe(adbs[row["emulator"]], row["address"], preview=preview and row is chosen))
    for row in rows:
        row["size"] = list(row["size"]) if row.get("size") else None
        row["chosen"] = bool(chosen is row)
        row["ok"] = bool(row["adb"] == "device" and row.get("royale") and display_ok(*(row.get("size") or (0, 0))))

    names = ", ".join(f"{i['name']} ({i['copies']} {'copy' if i['copies'] == 1 else 'copies'})" for i in installed)
    found = any(not item.get("error") for item in installed)
    steps = [_step("emulator", "MuMu Player", "pass" if found else "fail" if installed else "todo",
                   f"Found: {names}." if installed else "MuMu Player was not found on this PC.",
                   "This Setup checks MuMu Player only. Install MuMu, make a dedicated copy for Clash "
                   "Royale, then check again.")]
    live = chosen if chosen and chosen["adb"] == "device" else None
    if not rows:
        dev = _step("device", "Dedicated emulator", "todo", "No emulator copy found.",
                    "Make a copy in your emulator, start it, then check again.")
    elif chosen is None:
        dev = _step("device", "Dedicated emulator", "todo", "No copy is chosen for play yet.",
                    "Start the copy you want Crownlab to play on, then choose it.")
    elif live is None:
        dev = _step("device", "Dedicated emulator", "todo", f"{chosen['name']} {chosen['title']} is not running.",
                    "Start that copy in its emulator, then check again.")
    else:
        dev = _step("device", "Dedicated emulator", "pass", f"{chosen['name']} {chosen['title']} answers on ADB.",
                    f"Address {chosen['address']}.")
    steps.append(dev)

    def need(key, title):
        return _step(key, title, "wait", "Waiting for the emulator.", "This check runs on the copy chosen for play.")

    if live is None:
        steps += [need("android", "Android 12 or 15"), need("display", "Display settings"), need("game", "Clash Royale")]
    else:
        version = live.get("android")
        major = int(re.match(r"\d+", version).group()) if version and re.match(r"\d+", version) else None
        steps.append(_step("android", "Android 12 or 15", "pass" if major in (12, 15) else "fail",
                           f"Android {version}." if version else "Android version not read.",
                           "This setup profile requires Android 12 or 15; compatibility still needs validation."))
        w, h = live.get("size") or (None, None)
        good = display_ok(w, h)
        steps.append(_step("display", "Display settings", "pass" if good else "fail",
                           f"{w} × {h} · {live.get('dpi') or '–'} DPI." if w else "Screen size not read.",
                           "Portrait 9:16, like the phone game. Recommended: "
                           f"{SIZE[0]} × {SIZE[1]} at {SIZE[2]} DPI." + ("" if good else
                           " Change it in the emulator display settings (Crownlab does not change it).")))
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
            "checked_at": time.strftime("%H:%M:%S")}
