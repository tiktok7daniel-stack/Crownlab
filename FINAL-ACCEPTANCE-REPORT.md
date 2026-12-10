# Crownlab 8.1.0 — FINAL ACCEPTANCE REPORT (OPEN / NOT RELEASED)

This is the current evidence register, not a production approval. Baseline 99a5511 failed TypeScript compilation (TS6133, unused ICON), run 48537273967, job 149119812720. Prior run 48533595462 succeeded in packaging and installed import/supervisor self-test; the review draft does not contain the subsequent 7bb4ffb/99a5511 changes. The owner's earlier desktop test failed with supervisor stopped. Restore ref backup/pre-mumu-setup-20261210 is retained.

Changes in this review: remove unused icon mapping/imports, preserve TypeScript strictness; separate GUI child status from parent status and relay verified PID-bound terminal status; add two regression tests; include gui.py and launch.py in the installer overlay and file hash verification; add read-only local diagnostic. The GUI PID mismatch is a confirmed code defect, not yet proven the sole cause of the owner's failure.

| Requirement | Status | Test/evidence | Responsible files / remaining work |
|---|---|---|---|
| Baseline TypeScript build 99a5511 | FAIL | Run 48537273967, TS6133 | setup.tsx; fix submitted, rerun required |
| Windows installer previous 775981b | PASS | Run 48533595462, installed file checks and imports | workflow, installer; old candidate only |
| Current installer | NOT TESTED | New review build required | workflow |
| Locate/load/selection | PARTIAL | implementation and fixtures; current revision not executed on MuMu | mumu_setup_service.py, bridge.py, settings.py |
| Android 12/15 | NOT TESTED | No real Windows/MuMu device available | actual device tests |
| Dynamic ADB/reconnect | PARTIAL | code + fixture coverage; actual port changes unverified | mumu_setup_service.py |
| Display/DPI/rollback | PARTIAL | fixture tests; actual settings persistence unverified | mumu_setup_service.py |
| Root settings | PARTIAL | read-only ADB shell identity, no privilege escalation | official supported controls not validated |
| Automatic setup/device creation/install | PARTIAL | guided setup, official download link; not automatic installation or creation | supported vendor interface not verified |
| Readiness and all UI controls | PARTIAL | local checks; no complete live test | setup_check.py, setup.tsx, bridge.py |
| Reference archive | BLOCKED | RAR not retrievable in this turn from available file search | source archive and authorized contents |
| Visual parity / actual screenshots | NOT TESTED | screenshots are reference only; no real desktop capture | all modified UI pages |
| Supervisor real startup | FAIL | owner's prior screenshot; PID relay fix not yet validated on PC | gui.py, launch.py, startup_status.py |
| Parent/child regression | NOT TESTED | two new tests submitted, CI pending | test_startup_status.py |
| Settings preservation / reboot / stress | NOT TESTED | actual Windows sessions needed | settings.py, runtime |
| Signed download / rollback | PARTIAL | earlier isolated test success, no signed actual two-version install | signed_setup_download.py, update_transaction.py, update_supervisor.py |
| Update progress and complete restart | PARTIAL | detection/confirmation implemented; production update disabled | App.tsx, updater |
| Production signature and release | BLOCKED | owner-held private key; real acceptance tests incomplete | signing workflow; auto_apply=false |

Do not publish stable or enable auto_apply based on this report. Update each entry with exact run/commit/test evidence after verification. No third-party model or game-memory tooling imported. No real MuMu test or complete project-wide audit is claimed. The diagnostic only inventories files, metadata and log existence; it is not an end-to-end test. Owner may review actual logs before sharing excerpts.
