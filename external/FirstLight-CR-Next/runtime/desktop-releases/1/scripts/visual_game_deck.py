"""Open Clash Royale and compare the selected FirstLight deck with its share link."""

import os
import subprocess
import time
from tkinter import StringVar, simpledialog, ttk

from game_deck_link import compare_game_deck_link


def game_deck_panel(parent, ui, instance, launcher):
    panel = ttk.LabelFrame(parent, text="Clash Royale Deck", padding=8)
    status = StringVar(panel, value="Select your Model Deck and Tower Troop in Human VS AI.")

    def selection():
        editor = instance.model_deck0_editor
        deck, forms = editor.values()
        ui.validate_model_deck_roles(forms)
        if len(deck) != 8 or len(set(deck)) != 8:
            raise ValueError("Select eight distinct cards in Model Deck.")
        return deck, editor.tower_troop_id()

    def open_game():
        try:
            selection()
            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                       str(launcher), "-GameOnly"]
            if serial := os.environ.get("FIRSTLIGHT_GAME_SERIAL"):
                command.extend(("-Serial", serial))
            process = subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (ValueError, OSError) as error:
            status.set(str(error))
            return

        open_button.configure(state="disabled")
        status.set("Opening Clash Royale...")
        deadline = time.monotonic() + 45

        def poll():
            if process.poll() is None:
                if time.monotonic() < deadline:
                    panel.after(250, poll)
                    return
                process.kill()
                process.wait()
                process.stdout.close()
                status.set("Launch timed out. Check that the emulator is running and try again.")
            else:
                output, _ = process.communicate()
                if process.returncode == 0:
                    status.set("In Clash Royale, open the active deck for your 1v1 mode and share its link.")
                else:
                    status.set("Could not open Clash Royale. See the FirstLight log.")
                    instance._append_log(output.strip() or f"Game launcher exited: {process.returncode}")
            open_button.configure(state="normal")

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
    open_button = ttk.Button(controls, text="Open Clash Royale", command=open_game)
    open_button.pack(side="left", padx=(0, 6))
    ttk.Button(controls, text="Check Game Deck", command=check_deck).pack(side="left")
    ttk.Label(panel, textvariable=status, wraplength=480).pack(anchor="w")
    return panel
