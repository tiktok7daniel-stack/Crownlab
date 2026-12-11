"""Local CRForge 17.456 training runs, one per device, owned by Crownlab."""
import atexit
import csv
import json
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
_checkpoint_cache = {}
DECKS = ("starter", "hog", "giant", "lava")
OPPONENTS = ("self", "scripted", "random")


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


def list_runs():
    """Saved local checkpoints and their last completed evaluations, including older runs."""
    rows = []
    if not RUNS.is_dir():
        return rows
    for folder in sorted(RUNS.iterdir(), key=lambda p: p.name.casefold()):
        if not folder.is_dir() or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", folder.name):
            continue
        checkpoint = folder / "policy.pt"
        if not checkpoint.is_file():
            continue
        config = {}
        try:
            config = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            try:
                older = checkpoint_info(folder.name)
                config = {"decks": older["training_decks"].split(","), "opponent": older["opponent"],
                          "eval_opponent": older.get("eval_opponent", "unknown"), "device": older["device"]}
            except (OSError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired):
                pass
        evaluations = {}
        history = {}
        try:
            with (folder / "curve.csv").open(newline="", encoding="utf-8") as file:
                for row in csv.DictReader(file):
                    if row.get("deck") in DECKS:
                        score = {"wins": int(row["wins"]), "games": int(row["episodes"]),
                                 "update": int(row["update"]), "decisions": int(row["decisions"]),
                                 "opponent": row.get("eval_opponent") or config.get("eval_opponent", "unknown")}
                        evaluations[row["deck"]] = score
                        history.setdefault(row["deck"], []).append(score)
        except (OSError, ValueError, KeyError):
            pass
        active = next((device for device, row in _runs.items() if row[1] == folder.name and row[0].poll() is None), None)
        replay = folder / "training-latest.json"
        try:
            saved_update = int(json.loads((folder / "progress.json").read_text(encoding="utf-8"))["update"])
        except (OSError, ValueError, KeyError, TypeError):
            saved_update = max((e["update"] for e in evaluations.values()), default=0)
        rows.append({"name": folder.name, "checkpoint": str(checkpoint), "updated_at": checkpoint.stat().st_mtime,
                     "decks": config.get("decks") or list(evaluations), "opponent": config.get("opponent") or "unknown",
                     "eval_opponent": config.get("eval_opponent") or "unknown", "source": config.get("source") or "",
                     "device": active or config.get("device") or "unknown", "running": bool(active),
                     "replay": str(replay) if replay.is_file() else "",
                     "evaluations": evaluations, "history": {k: v[-6:] for k, v in history.items()},
                     "last_update": saved_update})
    return rows


def checkpoint_info(name):
    """Read an older checkpoint's original settings with the isolated CRForge Python."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name):
        raise ValueError("Invalid run name")
    path = RUNS / name / "policy.pt"
    if not path.is_file():
        raise FileNotFoundError(f"No saved checkpoint for {name}")
    stamp = path.stat().st_mtime_ns
    if name in _checkpoint_cache and _checkpoint_cache[name][0] == stamp:
        return _checkpoint_cache[name][1]
    python, _, _ = _paths()
    code = ("import json,sys,torch; c=torch.load(sys.argv[1],map_location='cpu',weights_only=True); "
            "a=c['args']; print(json.dumps({k:a.get(k) for k in "
            "('device','training_decks','opponent','eval_opponent','envs')}|{'update':c['update']}))")
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "PYTHONHOME")}
    result = subprocess.run([str(python), "-c", code, str(path)], capture_output=True, text=True, timeout=30,
                            cwd=str(ROOT), env=env, creationflags=NO_WINDOW)
    if result.returncode:
        raise RuntimeError(result.stderr[-500:] or "Cannot read saved checkpoint")
    info = json.loads(result.stdout)
    _checkpoint_cache[name] = (stamp, info)
    return info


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


def start(device, name, *, resume=False, minutes=60, updates=100000, decks="starter,hog,giant,lava", opponent="scripted", init_from=""):
    if device not in ("cuda", "cpu"):
        raise ValueError("Choose CPU or CUDA")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", name):
        raise ValueError("Run name: 1–48 letters, digits, underscore or dash")
    if type(resume) is not bool or type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("Minutes must be a whole number from 1 to 1440")
    if type(updates) is not int or not 1 <= updates <= 1000000:
        raise ValueError("Updates must be a whole number from 1 to 1000000")
    selected = decks.split(",") if isinstance(decks, str) else []
    if not 1 <= len(selected) <= 4 or len(set(selected)) != len(selected) or any(x not in DECKS for x in selected):
        raise ValueError("Choose one to four distinct training decks")
    if opponent not in OPPONENTS:
        raise ValueError("Choose self-play, scripted or random opponent")
    if not isinstance(init_from, str) or (init_from and not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", init_from)):
        raise ValueError("Choose a saved run to start from")
    if resume and init_from:
        raise ValueError("Continue an existing run or start a new one from saved weights")
    if init_from == name:
        raise ValueError("A new run needs a different name from its source")
    python, install, tables = _paths()
    folder = RUNS / name
    checkpoint = folder / "policy.pt"
    if resume != checkpoint.is_file():
        raise ValueError("Resume requires an existing checkpoint; a new run requires a new name")
    source_checkpoint = RUNS / init_from / "policy.pt" if init_from else None
    if source_checkpoint and not source_checkpoint.is_file():
        raise FileNotFoundError(f"No saved checkpoint for {init_from}")
    config_path = folder / "run.json"
    if resume and config_path.is_file():
        config = json.loads(config_path.read_text(encoding="utf-8"))
        if config.get("decks") != selected or config.get("opponent") != opponent or config.get("device") != device:
            raise ValueError("Resume must keep the original decks, opponent and device")
    with _lock:
        if any(row[0].poll() is None and row[1] == name for row in _runs.values()):
            raise ValueError("This run is already training")
        if device in _runs and _runs[device][0].poll() is None:
            raise ValueError(f"{device.upper()} training is already running")
        folder.mkdir(parents=True, exist_ok=True)
        stop_file = folder / "stop.request"
        stop_file.unlink(missing_ok=True)
        log = folder / "training.log"
        args = [str(python), "-u", str(SCRIPT), "--install", str(install), "--tables", str(tables),
                "--out", str(folder), "--general", "--training-decks", decks, "--device", device, "--opponent", opponent,
                "--eval-opponent", "random", "--envs", "8" if device == "cuda" else "4",
                "--threads", "2", "--steps", "128", "--eval-every", "10", "--eval-episodes", "8",
                "--minutes", str(minutes), "--updates", str(updates)]
        args += ["--stop-file", str(stop_file)]
        if resume:
            args.append("--resume")
        else:
            if source_checkpoint:
                args += ["--init-checkpoint", str(source_checkpoint)]
            config_path.write_text(json.dumps({"decks": selected, "opponent": opponent, "eval_opponent": "random",
                                               "device": device, "source": init_from}, indent=2) + "\n", encoding="utf-8")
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
            (row[2] / "stop.request").write_text("stop\n", encoding="utf-8")
            try:
                row[0].wait(timeout=30)
            except subprocess.TimeoutExpired:
                return {**_view(device), "note": "Finishing the current update before saving. Check again shortly."}
        return _view(device)


def _shutdown():
    with _lock:
        for process, *_ in _runs.values():
            if process.poll() is None:
                process.terminate()


atexit.register(_shutdown)
