"""Open Clash Royale and compare the selected FirstLight deck with its share link."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
from tkinter import StringVar, filedialog, simpledialog, ttk

from game_deck_link import compare_game_deck_link


def game_deck_panel(parent, ui, instance, launcher, settings_path):
    panel = ttk.LabelFrame(parent, text="Clash Royale Deck", padding=8)
    status = StringVar(panel, value="Select your Model Deck and Tower Troop in Human VS AI.")

    def link_mumu():
        chosen = filedialog.askopenfilename(
            parent=panel, title="Select the MuMuPlayer desktop shortcut or executable",
            filetypes=(("MuMu shortcut", "*.lnk"), ("MuMu executable", "*.exe")),
        )
        if not chosen:
            return
        try:
            path = Path(chosen).resolve(strict=True)
            if path.suffix.casefold() not in {".lnk", ".exe"}:
                raise ValueError("Choose the MuMuPlayer shortcut or executable.")
            temporary = settings_path.with_suffix(".tmp")
            temporary.write_text(json.dumps({"launcher": str(path)}), encoding="utf-8")
            temporary.replace(settings_path)
        except (OSError, ValueError) as error:
            status.set(str(error))
            return
        status.set(f"Saved {path.name}. Select Open Clash Royale to verify the connection.")

    def selection():
        editor = instance.model_deck0_editor
        deck, forms = editor.values()
        ui.validate_model_deck_roles(forms)
        if len(deck) != 8 or len(set(deck)) != 8:
            raise ValueError("Select eight distinct cards in Model Deck.")
        return deck, editor.tower_troop_id()

    def run_game_command(*, screen_check=False):
        try:
            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                       str(launcher), "-GameOnly"]
            if screen_check:
                command.append("-ScreenCheck")
            if settings_path.is_file():
                linked = json.loads(settings_path.read_text(encoding="utf-8"))["launcher"]
                if not Path(linked).is_file():
                    raise ValueError("The saved MuMu shortcut has moved. Select Link MuMu again.")
                command.extend(("-MumuLauncher", linked))
            if serial := os.environ.get("FIRSTLIGHT_GAME_SERIAL"):
                command.extend(("-Serial", serial))
            process = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, ValueError, KeyError) as error:
            status.set(str(error))
            return

        open_button.configure(state="disabled")
        screen_button.configure(state="disabled")
        status.set("Checking the MuMu screen..." if screen_check else "Opening Clash Royale...")
        def collect():
            try:
                output, _ = process.communicate(timeout=95)
                return process.returncode, output
            except subprocess.TimeoutExpired:
                process.kill()
                output, _ = process.communicate()
                return None, output

        executor = ThreadPoolExecutor(max_workers=1)
        result = executor.submit(collect)
        executor.shutdown(wait=False)

        def poll():
            if not result.done():
                panel.after(250, poll)
                return
            try:
                code, output = result.result()
                if code == 0 and screen_check:
                    detail = next((line for line in output.splitlines()
                                   if line.startswith("LIVE SCREEN CHECK OK")), None)
                    status.set(detail or "Screen check returned no result.")
                    instance._append_log(detail or output.strip() or status.get())
                elif code == 0:
                    status.set("In Clash Royale, open the active deck for your 1v1 mode and share its link.")
                elif code is None:
                    status.set("Launch timed out. Check that the emulator is running and try again.")
                else:
                    detail = next((line.strip() for line in output.splitlines()
                                   if line.strip() and not line.startswith(("At ", "+", "    +"))),
                                  f"Game launcher exited: {code}")
                    # PowerShell places the exception before its source location.
                    if "At " in output:
                        detail = output.split("\nAt ", 1)[0].strip().splitlines()[-1]
                    status.set(detail[:350])
                if code != 0:
                    instance._append_log(output.strip() or str(status.get()))
            except OSError as error:
                status.set(str(error))
            open_button.configure(state="normal")
            screen_button.configure(state="normal")

        panel.after(250, poll)

    def check_deck():
        try:
            deck, tower = selection()
            link = simpledialog.askstring(
                "Check Game Deck", "Paste the Share Deck link for your active 1v1 deck.", parent=panel,
            )
            if link is None:
                return
            cards_match, tower_matches = compare_game_deck_link(link, deck, tower)
        except ValueError as error:
            status.set(str(error))
            return
        if cards_match and tower_matches:
            status.set("The eight cards and Tower Troop match. Check special slots in-game, then tap Battle.")
        else:
            cards = "match" if cards_match else "differ"
            troop = "matches" if tower_matches else "differs"
            status.set(f"Cards {cards}. Tower Troop {troop}. Select the correct deck and check again.")

    controls = ttk.Frame(panel)
    controls.pack(fill="x", pady=(0, 4))
    open_button = ttk.Button(controls, text="Open Clash Royale", command=run_game_command)
    open_button.pack(side="left", padx=(0, 6))
    screen_button = ttk.Button(controls, text="Check Live Screen",
                               command=lambda: run_game_command(screen_check=True))
    screen_button.pack(side="left", padx=(0, 6))
    ttk.Button(controls, text="Link MuMu…", command=link_mumu).pack(side="left", padx=(0, 6))
    ttk.Button(controls, text="Check Game Deck", command=check_deck).pack(side="left")
    ttk.Label(panel, textvariable=status, wraplength=480).pack(anchor="w")
    return panel
