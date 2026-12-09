"""Manage the local loaded policy process from the unchanged visual UI.
No device transport, match execution or input dispatch.
"""
import atexit
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / "ui" / "visual-english" / "local-paths.json"


def save_selection(ui, instance):
    model = Path(instance.model_checkpoint_var.get()).resolve(strict=True)
    if not model.is_file():
        raise ValueError("Select a model checkpoint file")
    manifest = json.loads((ROOT / "upstream/firstlight/checkpoints/manifest.json").read_text(encoding="utf-8"))
    with model.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    matches = [r for r in manifest["models"] if r["sha256"] == digest and r["bytes"] == model.stat().st_size]
    if len(matches) != 1:
        raise ValueError("Checkpoint does not match the verified FirstLight release")
    editor = instance.model_deck0_editor
    deck, forms = editor.values()
    ui.validate_model_deck_roles(forms)
    if len(deck) != 8 or len(set(deck)) != 8 or len(forms) != 8:
        raise ValueError("Select eight distinct cards and valid forms")
    data = {"version": "FirstLight Session Selection V1",
            "model_path": str(model), "model_release_path": matches[0]["path"],
            "model_sha256": digest, "runtime_profile": "firstlight-original",
            "card_data": "15.535", "deck": list(deck), "forms": list(forms),
            "tower_troop_id": editor.tower_troop_id(),
            "official_deck_match_verified": False, "policy_started": False,
            "game_inputs_enabled": False}
    out = ROOT / "reports" / "session-selection" / str(time.time_ns())
    out.mkdir(parents=True, exist_ok=False)
    path = out / "session.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
    return path


def main():
    settings = json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
    original = Path(settings["original"]).resolve(strict=True)
    stage = Path(settings["stage"]).resolve(strict=True)
    options = (SETTINGS.parent / "bootstrap", stage / "bootstrap", stage)
    bootstrap = next((p for p in options if (p / "sitecustomize.py").is_file() and
                      (p / "visual_translation.py").is_file()), None)
    if bootstrap is None:
        raise RuntimeError("Original visual translation bootstrap not found")
    os.environ["FIRSTLIGHT_VISUAL_ORIGINAL"] = str(original)
    os.environ["FIRSTLIGHT_VISUAL_STAGE"] = str(stage)
    os.environ["PYTHONPATH"] = str(bootstrap) + os.pathsep + os.environ.get("PYTHONPATH","")
    os.chdir(original)
    sys.path[:0] = [str(bootstrap), str(original)]
    import runpy
    runpy.run_path(str(bootstrap / "sitecustomize.py"), run_name="firstlight_visual_bootstrap")
    from native_runner import user_interface as ui
    if type(ui.__loader__).__module__ != "visual_translation":
        raise RuntimeError("Visual translation overlay not active; refusing unverified UI")
    from tkinter import messagebox
    original_init = ui.CRHarnessInterface.__init__

    def init(self, root, *args, **kwargs):
        original_init(self, root, *args, **kwargs)
        if root.bind("<F9>") or root.bind("<F10>"):
            raise RuntimeError("F9 or F10 already assigned; existing behavior preserved")

        state = {"proc": None, "log": None, "ready": False, "stop_at": None}
        python = ROOT / "upstream" / "firstlight" / ".venv" / "Scripts" / "python.exe"
        runner = ROOT / "scripts" / "prepare_selected_policy.py"

        def cleanup():
            proc = state["proc"]
            if proc is not None and proc.poll() is None:
                try:
                    if proc.stdin is not None and not proc.stdin.closed:
                        proc.stdin.close()
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
                except OSError:
                    if proc.poll() is None:
                        proc.kill()
            state["proc"] = None

        def poll():
            proc = state["proc"]
            if proc is None:
                return
            try:
                content = state["log"].read_text(encoding="utf-8", errors="replace")
            except OSError:
                content = ""
            if not state["ready"] and "LOCAL POLICY READY" in content:
                state["ready"] = True
                self._append_log("LOCAL POLICY READY - selected model and deck are loaded on CUDA; no battle started.")
            status = proc.poll()
            if status is not None:
                state["proc"] = None
                if proc.stdin is not None and not proc.stdin.closed:
                    proc.stdin.close()
                self._append_log("Local policy process exited: " + str(status) + " | " + str(state["log"]))
                if status != 0 and state["stop_at"] is None:
                    messagebox.showerror("Local policy failed", content[-3500:] or str(state["log"]), parent=root)
                return
            if state["stop_at"] is not None and time.monotonic() - state["stop_at"] > 15:
                proc.kill()
            root.after(350, poll)

        def start(event=None):
            if state["proc"] is not None:
                self._append_log("Local policy is already running or stopping. Press F10 first.")
                return "break"
            try:
                if getattr(self,"busy",False) or getattr(self,"model_process",None) is not None:
                    raise RuntimeError("Stop the existing offline operation before preparing a local policy.")
                if not python.is_file() or not runner.is_file():
                    raise FileNotFoundError("Pinned Python or local policy runner missing.")
                path = save_selection(ui, self)
                log = path.parent / "policy-console.log"
                env = os.environ.copy()
                for key in ("PYTHONPATH", "FIRSTLIGHT_VISUAL_ORIGINAL", "FIRSTLIGHT_VISUAL_STAGE"):
                    env.pop(key, None)
                with log.open("xb") as stream:
                    proc = subprocess.Popen(
                        [str(python), "-u", str(runner), "--session", str(path)],
                        cwd=str(ROOT), env=env, stdin=subprocess.PIPE, stdout=stream,
                        stderr=subprocess.STDOUT, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                state.update(proc=proc, log=log, ready=False, stop_at=None)
                self._append_log("Loading selected local model and deck: " + str(path))
                root.after(350, poll)
            except Exception as error:
                messagebox.showerror("Local policy", str(error), parent=root)
            return "break"

        def stop(event=None):
            proc = state["proc"]
            if proc is None:
                self._append_log("No local policy process running.")
            elif state["stop_at"] is None:
                state["stop_at"] = time.monotonic()
                self._append_log("Stopping local policy...")
                try:
                    if proc.stdin is not None and not proc.stdin.closed:
                        proc.stdin.close()
                except OSError:
                    pass
            return "break"

        def on_destroy(event):
            if event.widget is root:
                cleanup()

        root.bind("<F9>", start)
        root.bind("<F10>", stop)
        root.bind("<Destroy>", on_destroy, add="+")
        atexit.register(cleanup)
        self._append_log("Local policy: select model and Model Deck in Human vs AI; F9 loads, F10 stops. No game inputs.")
    ui.CRHarnessInterface.__init__ = init
    sys.argv = [str(Path(ui.__file__))]
    return ui.main()


if __name__ == "__main__":
    raise SystemExit(main())
