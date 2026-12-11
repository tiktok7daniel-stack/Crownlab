"""Local CRForge 17.456 training runs, one per device, owned by Crownlab."""
import atexit
import os
import re
import subprocess
import threading
from pathlib import Path

from royale import simulation

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "train_crforge_general.py"
RUNS = Path.home() / ".CoC_Bot" / "royale_ai" / "general_17456"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_lock = threading.Lock()
_runs = {}


def _paths():
    engine = simulation.CRFORGE
    tables = simulation.crforge_tables()
    python = simulation.CRFORGE_PYTHON
    install = engine / "env" / "build" / "install" / "env"
    if not python.is_file() or tables is None or not (install / "lib").is_dir() or not SCRIPT.is_file():
        raise ValueError("CRForge Python, 17.456 tables, engine or training script is missing")
    if not tables.name.startswith("17.456."):
        raise ValueError("General training requires verified 17.456 tables")
    return python, install, tables


def status():
    with _lock:
        return {device: _view(device) for device in ("cuda", "cpu")}


def _view(device):
    row = _runs.get(device)
    if not row:
        return {"device": device, "running": False}
    process, name, folder, log = row
    code = process.poll()
    try:
        tail = log.read_text(encoding="utf-8", errors="replace")[-1600:]
    except OSError:
        tail = ""
    return {"device": device, "running": code is None, "exit_code": code,
            "name": name, "folder": str(folder), "checkpoint": str(folder / "policy.pt"),
            "log": str(log), "tail": tail}


def start(device, name, *, resume=False, minutes=60, updates=100000, decks="starter,hog,giant,lava"):
    if device not in ("cuda", "cpu"):
        raise ValueError("Choose CPU or CUDA")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name):
        raise ValueError("Run name: 1–48 letters, digits, underscore or dash")
    if type(resume) is not bool or type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("Minutes must be a whole number from 1 to 1440")
    if type(updates) is not int or not 1 <= updates <= 1000000:
        raise ValueError("Updates must be a whole number from 1 to 1000000")
    selected = decks.split(",") if isinstance(decks, str) else []
    if not 1 <= len(selected) <= 4 or len(set(selected)) != len(selected) or any(x not in ("starter", "hog", "giant", "lava") for x in selected):
        raise ValueError("Choose one to four distinct training decks")
    python, install, tables = _paths()
    folder = RUNS / name
    checkpoint = folder / "policy.pt"
    if resume != checkpoint.is_file():
        raise ValueError("Resume requires an existing checkpoint; a new run requires a new name")
    with _lock:
        if any(row[0].poll() is None and row[1] == name for row in _runs.values()):
            raise ValueError("This run is already training")
        if device in _runs and _runs[device][0].poll() is None:
            raise ValueError(f"{device.upper()} training is already running")
        folder.mkdir(parents=True, exist_ok=True)
        log = folder / "training.log"
        args = [str(python), "-u", str(SCRIPT), "--install", str(install), "--tables", str(tables),
                "--out", str(folder), "--general", "--training-decks", decks, "--device", device, "--opponent", "scripted",
                "--eval-opponent", "scripted", "--envs", "8" if device == "cuda" else "4",
                "--threads", "2", "--steps", "128", "--eval-every", "10", "--eval-episodes", "8",
                "--minutes", str(minutes), "--updates", str(updates)]
        if resume:
            args.append("--resume")
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME")}
        env["PYTHONIOENCODING"] = "utf-8"
        with log.open("a", encoding="utf-8") as output:
            process = subprocess.Popen(args, cwd=str(ROOT), stdout=output, stderr=subprocess.STDOUT,
                                       env=env, creationflags=NO_WINDOW)
        _runs[device] = (process, name, folder, log)
        return _view(device)


def stop(device):
    if device not in ("cuda", "cpu"):
        raise ValueError("Choose CPU or CUDA")
    with _lock:
        row = _runs.get(device)
        if row and row[0].poll() is None:
            row[0].terminate()
            try:
                row[0].wait(timeout=3)
            except subprocess.TimeoutExpired:
                row[0].kill()
                row[0].wait(timeout=3)
        return _view(device)


def _shutdown():
    with _lock:
        for process, *_ in _runs.values():
            if process.poll() is None:
                process.terminate()


atexit.register(_shutdown)
