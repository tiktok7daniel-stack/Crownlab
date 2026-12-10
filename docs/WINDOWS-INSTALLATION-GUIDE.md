# Windows installation and recovery — review only
No approved 8.1.0 installer is available at this baseline. Use only a candidate supplied through an authorized private channel. Never install a mismatched or invalidly signed candidate.

1. Run check-windows-environment.ps1 from standard PowerShell with optional explicit install/MuMu/ADB paths. Resolve failures and review unknowns. Do not relax execution policy system-wide.
2. Obtain exact installer, trusted SHA-256, signer thumbprint and source commit from approved release. Run verify-installer.ps1 -Installer <path> -ExpectedSha256 <hash> -ExpectedSignerThumbprint <trusted thumbprint>. A deliberately unsigned private review requires explicit -ReviewUnsigned; never mark it production.
3. Existing installation: close Crownlab normally, confirm no update or session in progress. Preserve the old installer and known-good version. Source settings.py and README identify %USERPROFILE%\.CoC_Bot, including settings/<id>.json and user sessions/decks/favorites/models. Treat entire tree as private.
4. Optional local backup: with explicit approval, copy .CoC_Bot to a new owner-only location on a trusted local volume; do not upload, overwrite, or follow junctions/symlinks. Verify copy inventory and access control. If account secrets are present, protect as sensitive; do not include in support logs. Actual migration schema compatibility still untested.
5. Clean install: choose installer-supported directory, no overwrite of existing working app; record directory and version. Do not assume install path from historical PACKAGE.json. Upgrade only via approved installer/updater and after backup. Validate metadata and actual GUI startup, settings, and QA acceptance before replacing stable.
6. On failure: stop installation/update, preserve logs and data, keep old installer, use approved rollback; do not manually change activation marker or delete user settings. Restore backup only after app shutdown, owner approval and schema compatibility check.
7. Uninstall via Windows Installed Apps or approved uninstaller; review data-retention prompt, preserve user data. Reinstall verified candidate. If reverting versions, use approved rollback path, not unverified downgrade.

## User guide — feature statuses
README documents launcher Crownlab.exe and historical sidebar. Baseline source builds and browser smoke passes, not proof of installed desktop. Setup/Locate MuMu/Load MuMu/Dedicated Emulator/Open Emulator/Refresh Devices/Android Device/Display/Root/Set up everything/Readiness: not accepted live; use only documented supported controls, no automatic changes outside authorized test. Play, Decks, Hero, Evolution, Evo or Hero, compact window, Settings: await Agent 02/03 acceptance; do not promise behavior. Automatic update disabled for production review. F9 documented as historical stop control; verify current behavior. No game session is required for installation diagnostics.

## Troubleshooting
| Symptom | Diagnose / safe action | Evidence / owner |
|---|---|---|
| Supervisor stopped | inspect launcher stage, check matching PID/startup readiness; preserve logs, restart only after normal shutdown | launcher error and timestamps / A1 |
| App does not open | verify installer hash, install identity and runtime presence; check Windows event details locally | metadata and redacted event excerpt / A1 |
| Missing runtime | compare manifest and lock, reinstall approved package; official VC++ runtime if needed | missing file name / A1 |
| Blank UI | check web dist and Qt module, capture sanitized screenshot; do not disable security | renderer error / A1/A2 |
| MuMu not found | verify vendor installation path; use supported Locate control after acceptance | version, path redacted / A1 |
| ADB connection failed | verify vendor ADB availability and emulator status; use vendor documentation | redacted diagnostic / A1 |
| Unsupported Android | compare vendor version and accepted matrix, don't modify system or data | versions / A1/A3 |
| Display configuration failed | preserve prior settings, stop changes, use official supported settings | before/after status / A1 |
| Installation failed | retain prior app, review installer logs privately, verify disk | hash, error code / A1/A4 |
| Update download failed | check HTTPS, access and selected release; never share token | HTTP status, release tag / A1/A4 |
| Invalid signature | stop immediately; request approved signed asset | digest, signature status / A1/A4 |
| Restart failed | use supported recovery, retain old install | sanitized stage and error / A1 |
| GitHub permissions | owner checks private access and job token policy | HTTP status and run link / A4 |

Support tool get-install-report.ps1 -InstallRoot <path> emits only allowlisted metadata and presence flags. Actual log path may be reported by launcher or CF_STARTUP_STATUS; review locally and share only redacted excerpts. Never share settings, account data, tokens, private keys or raw environment.

## Optional backup utility
Use backup-selected-settings.ps1 with -RelativeFile crownlab_window.json or an explicitly selected settings/<id>.json and -Destination <new local directory>. Default is preview. Only use -Execute after closing the application and verifying the destination parent is owner-only and not cloud-synced; interactive confirmation is enabled. Selected JSON may contain sensitive local settings. The tool does not read or print contents, upload, overwrite, change permissions or restore. It is not a full data-tree backup. Preserve other files manually using the reviewed process above. Tool not executed on Windows.

## Phase 2 — data and activation corrections
Verified source: settings.py GLOBAL_PATH = ~/.CoC_Bot/app_settings.json; SETTINGS_DIR = ~/.CoC_Bot/settings/<safe_id>.json (Unicode letters/numbers, hyphen/underscore); royale/deck_library.py STORE = ~/.CoC_Bot/royale_decks.json; royale/session_log.py ROOT = ~/.CoC_Bot/royale_sessions; royale/replay_center.py CASES = ~/.CoC_Bot/replay_cases; log.py LOG_DIR = ~/.CoC_Bot/debug in normal mode. Source settings contain credential fields; never export contents for support. New selected backup supports global/window/account/deck JSON, including real deck path, rejects non-private destination ACLs, source/destination reparse points, duplicates and overwrite; preview remains default. Explicit -DataRoot is for authorized alternate data locations and synthetic fixtures, not a migration mechanism. The destination must be a non-cloud-synced local volume with ACL allowing only the current user, SYSTEM and local Administrators. This is intentionally conservative; do not loosen it merely to make backup succeed. Sessions, replays, avatars, favorites and model files are NOT copied by this selective tool; preserve full private data separately after explicit approval and before migration. No real user data accessed or migrated.
Support report follows the actual crownlab-current.txt activation pointer (update_transaction.py) and versions/vX.Y.Z-<16 hex>; reports invalid pointer without silently falling back to root. Debug location is %USERPROFILE%/.CoC_Bot/debug; use launcher startup status for startup-specific logs. Redact manually; report tool never reads log bodies.
Migration acceptance: stop all app processes; make owner-approved local full backup and verify hashes; compare old and new schemas using synthetic accounts/decks with no secrets; install side by side; validate global account IDs, selected device settings, deck identifiers/order, history visibility, no silent writes on startup, rollback restores previous package and schema compatibility. Do not restore settings blindly across schema changes. Production migration remains not tested.
