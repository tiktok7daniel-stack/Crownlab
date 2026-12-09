"""Export an explicitly chosen model/deck from the unchanged visual interface.

Selection only: no game connection, inputs or policy execution.
"""
import hashlib
import json
import os
from pathlib import Path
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
        if root.bind("<F9>"):
            raise RuntimeError("F9 already assigned; existing behavior preserved")
        def export(event=None):
            try:
                path = save_selection(ui, self)
                self._append_log("Verified model and deck selection saved: " + str(path))
                messagebox.showinfo("Session prepared", str(path), parent=root)
            except Exception as error:
                messagebox.showerror("Session selection", str(error), parent=root)
            return "break"
        root.bind("<F9>", export)
        self._append_log("Choose model and Model-side deck in Human vs AI; press F9 to save session selection.")
    ui.CRHarnessInterface.__init__ = init
    sys.argv = [str(Path(ui.__file__))]
    return ui.main()


if __name__ == "__main__":
    raise SystemExit(main())
