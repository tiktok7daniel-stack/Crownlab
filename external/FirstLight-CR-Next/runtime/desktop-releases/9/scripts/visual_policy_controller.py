"""Manage the local loaded policy process from the unchanged visual UI.
No device transport, match execution or input dispatch.
"""
import atexit
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time

CODE_ROOT = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("FIRSTLIGHT_PROJECT_ROOT", CODE_ROOT)).resolve()
SETTINGS = ROOT / "ui" / "visual-english" / "local-paths.json"


AI_PLAYERS_TITLE = re.compile(r"(?:6[. :)\t]*\s*)?ai\s+vs\.?\s+players?", re.IGNORECASE)


def find_players_tab(widget, notebook_type):
    """Find the visual tab even when the editor lives inside a nested frame."""
    if isinstance(widget, notebook_type):
        for tab_id in widget.tabs():
            title = widget.tab(tab_id, "text")
            if AI_PLAYERS_TITLE.fullmatch(" ".join(title.split())):
                return widget.nametowidget(tab_id)
    for child in widget.winfo_children():
        found = find_players_tab(child, notebook_type)
        if found is not None:
            return found
    return None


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
    from tkinter import StringVar, filedialog, messagebox, ttk
    from visual_game_deck import game_deck_panel
    from visual_update_menu import install_update_menu
    original_init = ui.CRHarnessInterface.__init__

    def init(self, root, *args, **kwargs):
        original_init(self, root, *args, **kwargs)
        if root.bind("<F9>") or root.bind("<F10>"):
            raise RuntimeError("F9 or F10 already assigned; existing behavior preserved")

        state = {"proc": None, "log": None, "ready": False, "stop_at": None, "check": False, "replay": False}
        check_status = StringVar(root, value="Idle")
        check_reveals = StringVar(root, value="")
        start_check_button = start_replay_button = stop_check_button = None
        python = ROOT / "upstream" / "firstlight" / ".venv" / "Scripts" / "python.exe"
        runner = CODE_ROOT / "scripts" / "prepare_selected_policy.py"

        def update_check_buttons():
            if start_check_button is None:
                return
            running = state["proc"] is not None
            can_stop = running and state["check"] and state["stop_at"] is None
            start_check_button.configure(state="disabled" if running else "normal")
            start_replay_button.configure(state="disabled" if running else "normal")
            stop_check_button.configure(state="normal" if can_stop else "disabled")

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
            if not state["ready"] and "LOCAL POLICY READY" in content.splitlines():
                state["ready"] = True
                if state["check"]:
                    prefix = ("ANNOTATED REPLAY CHECK PASSED " if state["replay"]
                              else "UNKNOWN OPPONENT CHECK PASSED ")
                    result = next((line.removeprefix(prefix) for line in content.splitlines()
                                   if line.startswith(prefix)), None)
                    if result is not None:
                        detail = result if state["replay"] else "Fixture opponent cards revealed: " + result
                        check_reveals.set(detail)
                        self._append_log(prefix + result)
                    if state["stop_at"] is None:
                        check_status.set("Passed. Local policy loaded on CUDA." if result else "Result unavailable")
                else:
                    self._append_log("LOCAL POLICY READY - selected model and deck are loaded on CUDA; no battle started.")
            status = proc.poll()
            if status is not None:
                state["proc"] = None
                if state["check"]:
                    failed = status != 0 and state["stop_at"] is None
                    check_status.set("Check failed" if failed else "Stopped")
                update_check_buttons()
                if proc.stdin is not None and not proc.stdin.closed:
                    proc.stdin.close()
                self._append_log("Local policy process exited: " + str(status) + " | " + str(state["log"]))
                if status != 0 and state["stop_at"] is None:
                    messagebox.showerror("Local policy failed", content[-3500:] or str(state["log"]), parent=root)
                return
            if state["stop_at"] is not None and time.monotonic() - state["stop_at"] > 15:
                proc.kill()
            root.after(350, poll)

        def start(event=None, *, check=False, replay=False):
            if state["proc"] is not None:
                self._append_log("Local policy is already running or stopping. Press F10 first.")
                return "break"
            try:
                if getattr(self,"busy",False) or getattr(self,"model_process",None) is not None:
                    raise RuntimeError("Stop the existing offline operation before preparing a local policy.")
                if not python.is_file() or not runner.is_file():
                    raise FileNotFoundError("Pinned Python or local policy runner missing.")
                replay_path = None
                if replay:
                    path_choice = filedialog.askopenfilename(
                        parent=root, title="Open Annotated Offline Replay",
                        filetypes=(("JSON files", "*.json"),),
                    )
                    if not path_choice:
                        return "break"
                    replay_path = Path(path_choice).resolve(strict=True)
                path = save_selection(ui, self)
                log = path.parent / "policy-console.log"
                env = os.environ.copy()
                for key in ("PYTHONPATH", "FIRSTLIGHT_VISUAL_ORIGINAL", "FIRSTLIGHT_VISUAL_STAGE"):
                    env.pop(key, None)
                command = [str(python), "-u", str(runner), "--session", str(path)]
                if replay_path:
                    command.extend(("--annotated-replay", str(replay_path)))
                elif check:
                    command.append("--check-unknown-opponent")
                with log.open("xb") as stream:
                    proc = subprocess.Popen(
                        command,
                        cwd=str(ROOT), env=env, stdin=subprocess.PIPE, stdout=stream,
                        stderr=subprocess.STDOUT, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                state.update(proc=proc, log=log, ready=False, stop_at=None, check=check or replay, replay=replay)
                if check or replay:
                    source = "annotated replay" if replay else "synthetic observations"
                    check_status.set(f"Loading selected policy and checking {source}...")
                    check_reveals.set("")
                update_check_buttons()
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
                if state["check"]:
                    check_status.set("Stopping local policy...")
                update_check_buttons()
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

        def attach_players_controls(event=None):
            nonlocal start_check_button, start_replay_button, stop_check_button
            if start_check_button is not None:
                return
            tab = find_players_tab(root, ttk.Notebook)
            if tab is None:
                return
            deck_panel = game_deck_panel(
                tab, ui, self, CODE_ROOT / "scripts" / "launch_unified.ps1",
                SETTINGS.parent / "mumu-link.json",
            )
            panel = ttk.LabelFrame(tab, text="Unknown Opponent Deck (Local Check)", padding=8)
            ttk.Label(panel, text="Uses the checkpoint, Model Deck and Tower Troop selected in Human VS AI.",
                      wraplength=480).pack(anchor="w")
            controls = ttk.Frame(panel)
            controls.pack(fill="x", pady=(6, 4))
            start_check_button = ttk.Button(controls, text="Start Local Check",
                                            command=lambda: start(check=True))
            start_check_button.pack(side="left", padx=(0, 6))
            start_replay_button = ttk.Button(controls, text="Check Annotated Replay…",
                                             command=lambda: start(replay=True))
            start_replay_button.pack(side="left", padx=(0, 6))
            stop_check_button = ttk.Button(controls, text="Stop Local Check", command=stop)
            stop_check_button.pack(side="left")
            ttk.Label(panel, textvariable=check_status, wraplength=480).pack(anchor="w")
            ttk.Label(panel, textvariable=check_reveals).pack(anchor="w")
            columns, rows = tab.grid_size()
            if rows:
                deck_panel.grid(row=rows, column=0, columnspan=max(1, columns), sticky="ew", padx=8, pady=8)
                panel.grid(row=rows + 1, column=0, columnspan=max(1, columns), sticky="ew", padx=8, pady=8)
            else:
                deck_panel.pack(fill="x", padx=8, pady=8)
                panel.pack(fill="x", padx=8, pady=8)
            update_check_buttons()
            self._append_log("AI vs Players controls are available.")

        install_update_menu(root, lambda: state["proc"] is not None or getattr(self, "busy", False)
                            or getattr(self, "model_process", None) is not None, self._append_log)
        root.bind("<<NotebookTabChanged>>", attach_players_controls, add="+")
        root.after_idle(attach_players_controls)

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
