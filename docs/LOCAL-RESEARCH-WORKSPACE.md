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

## Stage 2: local engine file inventory
- Added CRForge's read-only prerequisite panel with separate headless, native visualizer and model-visualizer statuses. It reports pinned table version, card table structure, Python, Java, JDK, JARs and required visualizer source files, without launching or installing anything. Files found does not mean executable or licensed.
- Optional environment variable CROWNLAB_RESEARCH_ROOT points to an owner-provisioned folder containing crforge/, python/Scripts/python.exe and cache/tables/<locked-version>/. The three existing CLASH_FARMER_CRFORGE* environment overrides take precedence. Restart Crownlab after changing these variables. Legacy defaults still work. No paths on the owner's PC were changed.
- Table discovery uses the exact data lock, not the newest cached version. Corrupt/missing lock or malformed tables are reported. This is not a full integrity check.
- Next gate: use the actual authorized Windows research environment, validate Python imports and Java compatibility, run a small offline headless smoke test and open the real standalone visualizer. No installer build, download, training, or official game access in this stage.

## Stage 3 — execution attempt, 2026-12-10
Tested source revision: 72c067600bec270d3de8a2562b14abae66bb74d5. Actual environment: Linux x86_64, not the owner's Windows installation.
- Retrieved the exact preflight module and test source and checked local Git blob hashes against GitHub: d15a4ec3d61b6e152765cc419d3101020a814c38 and 20eee21fb7ec7312115dc2a4c1fc0666dc547929.
- Executed `python -m unittest discover -s tests -v` against those two files in an isolated scratch folder: 6 tests passed in 0.056 s. These were fixture tests, not battles.
- Ran actual preflight inventory: Java and javac present; `java -version` and `javac -version` returned OpenJDK 21.0.12.1. The dedicated Windows Python, CRForge checkout, headless/desktop JARs, pinned tables and visualizer sources were absent in this environment. No configured research-root overrides. Direct `import crforge_env` raised ModuleNotFoundError.
- **Real CRForge battle and native window execution: BLOCKED, not passed.** No claim about the owner's PC or compatibility of Java 21 with the missing engine. No EXE build or release.

Next: on the authorized Windows research machine, from the repository root, confirm the configured engine folder, pinned data, and isolated Python exist. With those dependencies provisioned and their provenance reviewed, set the three existing CLASH_FARMER_CRFORGE* environment variables to the actual paths, then run a bounded offline smoke test using the dedicated Python:
```powershell
$env:PYTHONPATH = (Resolve-Path .\source\src).Path
& $env:CLASH_FARMER_CRFORGE_PYTHON -c "import crforge_env; print('CRForge import OK')"
if ($LASTEXITCODE -ne 0) { throw 'CRForge import failed' }
& $env:CLASH_FARMER_CRFORGE_PYTHON -m royale.simulation bench --engine crforge --battles 1
if ($LASTEXITCODE -ne 0) { throw 'Offline smoke failed' }
```
Require an actual completed battle, backend=crforge, positive tick count and finite timing, with no engine fallback. Run under a bounded external timeout and stop only the owned test process if necessary. This tests offline simulator operation only, not the official game. Native window lifecycle remains a separate gate.
