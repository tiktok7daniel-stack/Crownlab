FIRSTLIGHT VISUAL ENGLISH — translation-only preview
Source: the supplied ClashMaster-main visual UI archive.

Translated modules: native_runner/user_interface.py, visual_deck.py, native_overlay.py.
Original files, card artwork, layout code, and existing project launcher are not replaced.
The dedicated launcher uses the original project's configured Python and original assets.
It overlays three verified source files in this process only. The original workspace
continues to own runtime settings, checkpoints, and normal application logs.
No game connection, installation, or actions are performed by Install.ps1.
The original UI retains its existing functionality; installation only verifies the translation.
The three translated files were syntax-checked and compared structurally with their source:
only text and three English card-name display selections differ, plus English-only
card labels in the main UI and overlay.
External labels from modules not supplied (e.g. duel_modes.py) may remain untranslated.
The Windows GUI and original card assets were not available to test in this environment.
Close existing FirstLight windows before launching the new launcher.
