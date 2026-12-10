# Crownlab 8.1.0 — FINAL ACCEPTANCE REPORT (OPEN / NOT RELEASED)

This is the current evidence register, not a production approval. Baseline 99a5511 failed TypeScript compilation (TS6133, unused ICON), run 48537273967, job 149119812720. Prior run 48533595462 succeeded in packaging and installed import/supervisor self-test; the review draft does not contain the subsequent 7bb4ffb/99a5511 changes. The owner's earlier desktop test failed with supervisor stopped. Restore ref backup/pre-mumu-setup-20261210 is retained.

Changes in this review: remove unused icon mapping/imports, preserve TypeScript strictness; separate GUI child status from parent status and relay verified PID-bound terminal status; add two regression tests; include gui.py and launch.py in the installer overlay and file hash verification; add read-only local diagnostic. The GUI PID mismatch is a confirmed code defect, not yet proven the sole cause of the owner's failure.

| Requirement | Status | Test/evidence | Responsible files / remaining work |
|---|---|---|---|
| Baseline TypeScript build 99a5511 | FAIL | Run 48537273967, TS6133 | Historical failure retained |
| TypeScript build 5f6b8c5 | PASS | Run 48538678355, Build UI only succeeded | setup.tsx; strict checks retained |
| Browser smoke 5f6b8c5 | PASS | Run 48538678355, Offline browser smoke test succeeded | browser test only; not installed interactive desktop |
| Installer retention 7bb4ffb | FAIL | Run 48535693565: artifact quota and HTTP 403 draft creation | Repository artifact inventory returned zero on 2026-12-10; owner-level billing/policy not available through connector |
| Build evidence retention | PARTIAL | New workflow writes commit, size, SHA-256 and smoke result to job summary before upload; reduces artifact retention to one day | Does not resolve billing or permissions by itself |
| Interactive startup verifier | NOT TESTED | New local PowerShell script checks fresh verified readiness and matching clean-exit markers | Manual desktop run needed; no emulator or game actions |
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
| Parent/child regression | PASS | Run 48538678355 signed/update test step succeeded (includes startup status test suite) | isolated regression only; not actual installed GUI |
| Fresh readiness logging | NOT TESTED | two added positive/negative fixture tests; new build pending | test_update_supervisor.py |
| Settings preservation / reboot / stress | NOT TESTED | actual Windows sessions needed | settings.py, runtime |
| Signed download / rollback | PARTIAL | earlier isolated test success, no signed actual two-version install | signed_setup_download.py, update_transaction.py, update_supervisor.py |
| Update progress and complete restart | PARTIAL | detection/confirmation implemented; production update disabled | App.tsx, updater |
| Production signature and release | BLOCKED | owner-held private key; real acceptance tests incomplete | signing workflow; auto_apply=false |

Do not publish stable or enable auto_apply based on this report. Update each entry with exact run/commit/test evidence after verification. No third-party model or game-memory tooling imported. No real MuMu test or complete project-wide audit is claimed. The diagnostic only inventories files, metadata and log existence; it is not an end-to-end test. Owner may review actual logs before sharing excerpts.


## Independent review corrections
- Historical overlay workflow made manual-only. Fresh-source review stages the exact checked-out commit and rebuilt web distribution, without an old installer. It excludes historical app trees, local configs and external engines; missing gitlinks are explicitly recorded.
- New manifest code records every payload file's SHA-256 and size, toolchain, commit, dependency versions and both lock hashes. It rejects missing, additional, modified files and changed manifests. Inno can include the manifest through IncludeBuildManifest. Six fixture tests added, not yet verified by CI.
- Source-only workflow is not an installer build. Windows hash-locked runtime creation, compiler invocation and installed full-manifest verification still require integration. No production approval.
- Setup independent Load MuMu control uses the existing real backend setup_check. Actual Windows device and visual tests pending.
- Local startup verifier now resolves active version metadata and requires the exact active Python executable. Manual UI visibility is separate from startup and bridge checks. No actual Windows run here.
- Reference atlas inspected pages 2–4 and 25–27. Full visual audit and installed screenshots still outstanding.
- All acceptance rows remain evidence-scoped. No merge, release, signing, permission changes or deletion.

- Source review run 48542431447 failed at checkout (unconfigured legacy submodule URL, exit 128); tests did not run. Replaced checkout action with scoped authenticated git fetch and exact commit verification, without submodule enumeration or credential persistence.
- Manual resolve-lock produces a hash-pinned Windows wheel proposal only. Manual build-installer requires a reviewed committed source/requirements-windows.lock, validates exact installed dependency versions, builds a fresh runtime and launcher, seals the manifest, compiles an unsigned installer and checks every installed file in an isolated stage. No runtime lock yet committed. These new paths are NOT TESTED; they do not prove reproducibility, real UI or signed updating until executed.
- New lock parser and proposal fixture tests reject unhashed, duplicate, non-PyPI and mismatched dependency inputs. Await CI evidence. Production and main remain untouched.

- Independent continuation: source review run 48543308555 completed with FAILURE. Exact checkout, Python/Node setup, 19 contract tests and frontend build passed. The source-stage command failed with exit 128 because git archive invoked Git LFS smudge for excluded media/CoC_Bot_Demo_2026-05.mov after checkout authentication had been removed. Archive subprocess now explicitly disables LFS smudge and interactive credential prompts; excluded media remains excluded and unresolved pointers inside distributed paths remain fatal. Added two isolated regression tests for these cases. New CI verification pending; no fresh installer, live MuMu test or production release claimed.

## Agent 01 continuation after independent QA
- Source review 48544247444 succeeded (21 build contract tests, 1961 source files staged, offline browser smoke passed). Runtime lock and fresh installer were skipped.
- QA-003: reject malformed or non-array JSON before any bridge action dispatch, emit one error. QA-004: reject Windows device aliases (including extension variants), invalid characters and trailing dots/spaces. Added isolated dispatcher and path regression tests. Await CI and independent QA confirmation.
- Missing Windows lock now triggers a proposal-only resolver on development branch push; proposal printed to authorized CI log and job summary so artifact quota does not block review. No automatically committed lock, production publication, permission change or auto-apply. Installer gate still requires reviewed committed lock. QA-005 and QA-006 remain open.

## Agent 01 — Phase II Core follow-up
- CI 48548686245: 24 tests, frontend build, source staging and browser smoke passed; resolver failed because pure-python-adb has no published wheel. Official PyPI 0.3.0.dev0 sdist digest fixed in build_review_adb_wheel.py; fixed hash-pinned build tooling, two independent wheel builds required to match, local file permitted only for this exact dependency. Installer remains require-hashes / wheel-only and requires reviewed lock. This path is NOT TESTED and further dependency resolution may fail; no automatic lock approval.
- QA-008/009: guard non-object settings/deck JSON and invalid deck field shapes; warn and use defaults for reads, refuse overwriting malformed/unreadable existing files. Original data retained for manual recovery. QA-010: require positive backend acknowledgement before clearing dirty flags; block close/restart in known Qt window path on save failure. QA-011: integer-only startup PID in relay and supervisor. QA-012: reject non-object/wrong release metadata with ValueError. Await independent tests and live acceptance. QA-006 and QA-015 require separate legacy reachability and signed extracted-manifest design review; no production authorization.

## Build tool hash correction
- Core run 48550683644: all 28 contract tests, frontend build, source staging and browser smoke passed. Resolver stopped before building the ADB wheel because the setuptools 80.9.0 lock used the sdist hash while pip was correctly downloading the wheel. Independently checked PyPI release-file metadata (https://pypi.org/project/setuptools/80.9.0/ and https://pypi.org/project/wheel/0.45.1/); replaced only the setuptools hash with the official wheel SHA-256, retained wheel-only and require-hashes constraints. ADB source hash also matches official PyPI release metadata. New run required; no lock or installer accepted yet.

## Phase III — legacy update isolation and canonical root comparison
- QA-006: disable the legacy HTTP apply endpoint and direct legacy archive updater entry point unconditionally, preserving unrelated autostart helpers and the signed release flow. This deliberately removes unsigned in-place source updating, including in development checkouts. New no-network regression tests prove both entry points fail closed; independent retest pending.
- QA Windows snapshot run 48554888088 reported safe_child rejecting a temporary path alias in the final assertion of the newly added rollback test, after the earlier pointer/data assertions. Canonicalize root before containment comparison; new canonical-root regression test. Windows retest pending; no claim of actual rollback acceptance.
- QA-005 remains blocked on pyminitouch wheel resolution; QA-015 remains open pending trusted extracted payload verification. No production authorization.
