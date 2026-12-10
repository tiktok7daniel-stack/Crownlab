# Local research workspace: staged restoration

Scope: independent, offline simulation and model research only. No official game control, game-memory integration, third-party access bypass, or model redistribution changes. Setup and Settings remain separate.

## This commit
- Restore the existing FirstLight and CRForge routes under Research Lab; old training/simulation URLs resolve to those pages.
- Preserve AI model inventory, move monitoring views into their own group, and retain all source files and existing saved data.
- Use CRForge's own native visualizer as a separate Windows window, with the original title bar and controls. The app still manages only its own child processes.
- Require a desktop bridge and a valid model, deck and run configuration before local training; show missing model reasons. No training starts automatically.

## Next acceptance gates (not run in this commit)
1. Record native screenshots of the current installed app before replacing it.
2. Inventory authorized CRForge sources, game-rule tables, Java runtime, Python environment, and pinned model releases. The current simulator uses machine-specific paths by default (C:/AI/External-Survey/voonhous_crforge, C:/AI/crforge-venv/Scripts/python.exe, C:/AI/crforge-cache). These are not verified to exist on the user's PC or in a portable installer. Resolve paths and reviewed dependencies explicitly; do not silently fetch or redistribute third-party weights.
3. Validate offline engine startup, external window open/close/reopen, error reporting, navigation, and clean process shutdown. Preserve training artifacts when switching pages.
4. Run a small local synthetic simulation and review reproducibility and rule coverage; compare only against documented or authorized offline references.
5. Check training start/stop/resume, checkpoint persistence and evaluation with an authorized model, then evaluate an independent export offline. Do not equate simulator performance with actual game performance.
6. Run UI/TypeScript, Python, packaging and update tests on the final integrated commit; capture native before/after screenshots. Only then authorize a single signed release. No build or release was requested for this commit.

No guarantee of runtime readiness until these gates pass.
