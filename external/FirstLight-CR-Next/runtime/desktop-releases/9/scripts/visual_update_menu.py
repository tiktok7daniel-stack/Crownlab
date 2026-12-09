"""Connect the visual Settings menu to its desktop launcher."""
import json
import os
from pathlib import Path
import time
from tkinter import Menu, messagebox


def install_update_menu(root, busy, log):
    existing = root.cget("menu")
    menu = root.nametowidget(existing) if existing else Menu(root)
    settings = Menu(menu, tearoff=False)
    menu.add_cascade(label="Settings", menu=settings)
    root.configure(menu=menu)

    def check():
        session = os.environ.get("FIRSTLIGHT_UPDATE_SESSION")
        if not session:
            messagebox.showinfo("FirstLight Update", "Open FirstLight with the current FirstLight.exe to enable in-app updates.", parent=root)
            return
        if busy():
            messagebox.showinfo("FirstLight Update", "Stop the current operation before updating FirstLight.", parent=root)
            return

        directory = Path(session)
        response = directory / "response.json"
        try:
            response.unlink(missing_ok=True)
            (directory / "request").touch(exist_ok=False)
        except OSError as error:
            messagebox.showerror("FirstLight Update", str(error), parent=root)
            return

        settings.entryconfigure(0, state="disabled")
        log("Checking GitHub for updates...")
        deadline = time.monotonic() + 40

        def poll():
            try:
                result = json.loads(response.read_text(encoding="utf-8"))
            except FileNotFoundError:
                if time.monotonic() < deadline:
                    root.after(250, poll)
                    return
                result = {"state": "error", "message": "The updater timed out. Try again."}
            except (OSError, ValueError) as error:
                result = {"state": "error", "message": str(error)}
            settings.entryconfigure(0, state="normal")
            log(result["message"])
            if result["state"] == "ready" and not busy():
                close = root.protocol("WM_DELETE_WINDOW")
                if close:
                    root.tk.call(close)
                else:
                    root.destroy()
            elif result["state"] == "ready":
                messagebox.showinfo("FirstLight Update", "The update is ready. Close FirstLight after the current operation to restart.", parent=root)
            elif result["state"] == "error":
                messagebox.showerror("FirstLight Update", result["message"], parent=root)
            else:
                messagebox.showinfo("FirstLight Update", result["message"], parent=root)

        root.after(250, poll)

    settings.add_command(label="Check for Updates…", command=check)
