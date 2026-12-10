# Phase III — central read-only diagnostics and recovery

Run on local Windows, in the deployment branch or reviewed integrated checkout:

```powershell
& .\source\scripts\deployment\diagnose-crownlab.ps1 -InstallRoot 'C:\path\to\Crownlab' -ExpectedCommit '<FULL_SHA>' -ExpectedVersion '8.1.0'
```

Optional -ObservedUI Blank/Visible and -ObservedEmulator Disconnected/Connected are operator observations, not probes. Optional -StartupStatus is an existing crownlab-health-<64 hex>.json under install root; no token/path is exported. Markers are transient. No emulator/game commands, process termination, registry changes, downloads, writes, log body export or automatic repairs. The diagnostic reads bounded JSON shape/identity, checks runtime/web files, exact executable path candidates, activation pointer, update journal and selected settings. Process role, GUI, ADB connection, cryptographic trust, settings validity and recovery are not inferred from inventory.

| Symptom | Evidence | Recovery action (owner-controlled) |
|---|---|---|
| Supervisor stopped | NOT OBSERVED / UNKNOWN process path inventory | If launch expected, inspect local crownlab-supervisor-console.log, crownlab-child-console.log and crownlab-start.log; verify exact installed tree; start once from approved shortcut; don't kill unrelated Python. |
| Startup failure | Marker FAIL, missing runtime or inventory | Preserve logs, verify manifest and dependencies; use fresh verified reinstall in a new directory, never overwrite active tree. |
| Blank UI | Operator Blank, WebPayload status | Verify QtWebEngine module and dist; Agent 02/03 validate renderer and bridge; don't disable GPU/security as automatic repair. |
| MuMu connection failure | Operator Disconnected | Use approved Setup refresh, verify dedicated emulator identity and Android version; Agent 01/03 test actual ADB reconnect, no root/game changes. |
| Settings corruption | INVALID object shape | Preserve original, stop app normally, review selected files, backup to private nonsynced folder using backup-selected-settings.ps1. Restore only from separately verified known-good backup with owner approval; never delete invalid data automatically. |
| Install/update failure | version/hash/pointer/journal mismatch | Keep failed directory/logs and known-good version; verify hashes and signature, obtain supported recovery steps from Agent 01. |
| Rollback failure | missing previous payload or mismatch | Do not hand-edit activation pointer or journal; preserve both trees, use verified previous installer or revert disposable VM snapshot; actual recovery needs Agent 03 validation. |

No repair or restore function is represented as implemented. Real backup restoration, supervisor role, readiness and actual rollback require isolated Windows execution. Share only redacted structured report; local log bodies and settings may contain private data.

The read-only `verify-recovery-copy.ps1` checks selected known-good backup or restored-copy bytes against a separately retained trusted manifest. It verifies allowlisted paths, prevents links and duplicate selections, and refuses changed file hashes. It does not restore to the live profile or prove application rollback. For synthetic lab fixtures use the manifest emitted by `new-acceptance-lab.ps1` and retain its SHA independently.
