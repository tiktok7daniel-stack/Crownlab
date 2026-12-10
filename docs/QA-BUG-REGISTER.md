# Independent defect register — baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb

Severity is provisional until the exact candidate is retested.

| ID | Owner | Severity | Status | Evidence / location |
|---|---|---|---|---|
| QA-001 | Agent 02 (Bridge client) | HIGH | OPEN; reproduced locally | source/web/src/lib/bridge.ts, connect/call: waiting Map has no request timeout; missing Qt response leaves unresolved Promise and entry. |
| QA-002 | Agent 02 (Bridge client) | HIGH | OPEN; reproduced locally | bridge.ts, answered callback: deletes waiting entry then JSON.parse without catch; malformed reply throws and caller is never settled. |
| QA-003 | Agent 01 (Bridge server) | HIGH | OPEN; isolated excerpt reproduced | source/src/qt_ui/web/bridge.py, request: malformed JSON converted to []; zero-argument action can still dispatch. |
| QA-004 | Agent 01 (build) | MEDIUM | OPEN; isolated excerpt reproduced | source/scripts/build_source_candidate.py, safe_rel: checks traversal and colon, but not Windows reserved device names. |
| QA-005 | Agent 01 (release) | HIGH | OPEN; release gate | source/requirements-windows.lock absent at baseline; installer CI step requires reviewed lock and was skipped. |
| QA-006 | Agent 01 (legacy update) | HIGH | INVESTIGATE reachability | source/src/version.py and source/src/updater.py apply: legacy CoC_Bot branch archive, no signature verification or atomic transaction visible in this routine. Actual packaged UI route uses royale.updater; legacy reachability NOT TESTED. |
| QA-007 | Agent 02 (polling) | MEDIUM | INVESTIGATE runtime | source/web/src/lib/use-job.ts: 250 ms interval starts async polls without in-flight guard, generation check, or stale response filtering; slow response can overlap and overwrite newer state. |

## Reproduction and remediation

- QA-001: run bridge-regression.cjs, "missing reply" using synthetic silent Qt transport; require bounded timeout, rejection and pending entry cleanup (including connection timeout).
- QA-002: same script, malformed reply; require safe parse and rejection without an uncaught callback exception.
- QA-003: test_baseline_regressions.py feeds malformed JSON into the real extracted request method with a harmless fake action; require strict array validation before dispatch and exactly one error response. Test does not launch Qt or invoke actual actions.
- QA-004: same Python regression suite tests reserved Windows path components using the actual extracted safe_rel. Reject reserved device aliases and other invalid Windows characters before staging. Independently validate final artifact with verify_candidate.py.
- QA-005: inspect exact candidate tree and CI logs. Require reviewed committed lock, hash-verified wheel installation, pip check, actual installer artifact and installed manifest verification.
- QA-006: trace all imports/callers in packaged candidate. Remove or disable legacy updater from packaged entrypoints or route through the authenticated transactional updater; add isolated no-network contract tests proving legacy updates cannot bypass release trust. No live archive execution performed.
- QA-007: fake a slow job_poll (>250ms) and reorder responses, check monotonic sequence/job identity and bounded in-flight count. Require serialized/cancelable polling and stale response discard. Dedicated executable test for this finding not yet supplied.

No product fix made by QA. No tests marked PASS without recorded execution.

Executed isolated evidence: QA-001 returned pending instead of rejected; QA-002 threw from the signal callback; QA-003 dispatched the harmless action; QA-004 accepted all three reserved aliases. See QA-TEST-EVIDENCE.md.

## Phase II additions — original findings retained

| ID | Owner | Severity | Status | File / location |
|---|---|---|---|---|
| QA-008 | Agent 01 | HIGH | OPEN; isolated reproduction | source/src/settings.py:262-275 _merge/_read |
| QA-009 | Agent 01 | HIGH | OPEN; isolated reproduction | source/src/royale/deck_library.py:183-190 _load |
| QA-010 | Agent 01 | HIGH | OPEN; isolated reproduction | source/src/qt_ui/store.py:204-212 save_blocking |
| QA-011 | Agent 01 | LOW | OPEN; isolated reproduction | source/src/startup_status.py:73-88 relay_window_status |
| QA-012 | Agent 01 | MEDIUM | OPEN; isolated reproduction | source/src/royale/update_transaction.py:55-63 metadata |
| QA-013 | Agent 04 | HIGH | OPEN; static source failure | source/scripts/deployment/verify-installer.ps1:3,18-31 |
| QA-014 | Agent 02 | HIGH | OPEN; exact TypeScript source reproduction | source/web/src/lib/deck-workspace.ts:36-39 readDeckValue; deck-builder.tsx:28-43; play.tsx:49-64 |

### New reproduction / repair contracts

- QA-008: valid nonempty JSON array passed into _merge produces AttributeError, because shape is not checked. Validate object before merging, preserve defaults, report invalid settings and avoid silent destruction of the original. Test test_phase2_core.py::test_settings_non_object_recovers.
- QA-009: deck store containing JSON [] crashes _load on .get; malformed object field types also need validation. Validate top-level and nested fields, retain the original invalid file for repair; never overwrite it silently. Test test_deck_storage_non_object_recovers.
- QA-010: fake API returns {ok:false,error:"offline"} for both blocking POSTs. Store nonetheless sets _saved_APP and _saved_S to the new values and clears dirty. Require successful acknowledgements; preserve dirty/saved snapshots and surface error on failure. Test test_failed_blocking_save_is_not_clean.
- QA-011: JSON pid 42.0 compares equal to integer expected PID 42 and is relayed as readiness. Enforce integer type in received status and apply equivalent check in supervisor; this is a schema weakness, not proof of forged process identity. Test test_startup_pid_must_be_integer.
- QA-012: PACKAGE.json containing [] raises AttributeError rather than a controlled invalid-metadata error. Validate JSON shape, required release identity and error contract before accessing fields. Test test_update_metadata_non_object_rejected_cleanly.
- QA-013: exact deployment file from both raw and contents fetch contains a truncated ValidatePattern parameter declaration and duplicated script body. Fix syntax and retain signed/timestamp/hash checks. Run deployment-contract.ps1 parser/fixture test on Windows; it was not run here.
- QA-014: localStorage returns valid JSON missing draft.slots or active.cards as an object; readDeckValue trusts the TypeScript cast, while callers assume arrays. Validate known storage keys against expected schema, recover safely from older/corrupted values and preserve valid draft. Run deck-storage-regression.mjs; both negative cases failed.

QA-001–004 rerun: same failure outcomes, no changes to affected Core/UI blobs at pinned snapshots. QA-005 still release gate; QA-006 and QA-007 remain investigate. No item closed. No claim of full application execution.

### QA-015 — HIGH — Agent 01 — update package acceptance gap

Status: OPEN; isolated reproduction. At Core 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb, source/src/royale/update_transaction.py:64-70 validates release tag and presence of four files but not BUILD-MANIFEST.json, full source commit identity or the hashes of the extracted payload. update_supervisor.py:176-188 re-verifies the downloaded installer signature and bytes, then checks the installer exit code. This is separate from verifying the extracted files. The fresh-source acceptance contract requires both.

Reproduction: test_signed_acceptance_edges.py::test_staged_candidate_requires_build_manifest creates a harmless synthetic directory with the expected release tag and placeholder required files but no build manifest. validate_package accepts it. This is not a demonstration of unsigned installer execution or a signature bypass. Proposed repair: bind the reviewed build manifest/source commit to trusted release metadata and check the installed inventory against it before activation/health, keeping previous version on failure. If implemented in a distinct stage, replace this gate-level regression with an equivalent end-to-end isolated transaction test.

## Latest-fix checkpoint — supersedes statuses above, not historical evidence

Core 8a1b8dd12059366bb6cee11f7784c1ca1851c13f; UI 4a022c5e35f56a90682428aadad688a5cb2faafd; Deployment f93e53bd904158569e86e2a7fddae14c4fcfcbfd. No integrated build yet.

| IDs | Latest scoped result | Remaining gate |
|---|---|---|
| QA-001, QA-002 | PASS — independent three-case bridge harness on exact new UI bridge.ts; timeout and malformed response both fixed | Real Qt and integrated candidate |
| QA-003, QA-004 | PASS — original independent two-case regression on updated Core function excerpts | Full Core checkout / integrated candidate |
| QA-005 | FAIL / BLOCKED — current Core lock absent; CI 48548686245 failed resolving Windows wheel proposal: no matching distribution for pure-python-adb (source/src/requirements.txt:16). Manifest tests, frontend build, source stage and browser smoke passed; installer skipped. | Resolve reviewed dependency wheel/provenance strategy, without weakening hash verification; commit lock and build fresh candidate |
| QA-006 | INVESTIGATE — unchanged legacy path | Prove release path isolation |
| QA-007 | PASS — independent polling harness (3 cases, 100 simultaneous calls, stale response, bounded history) on exact new job-polling.ts | Real React/Qt lifecycle and integrated load |
| QA-013 | PASS within Agent 04 Windows fixture scope — fixed parser; independently checked GitHub Actions run 48547735509, 17/17 each shell; identical tool blobs at current head | Actual signed installer and independent acceptance harness |
| QA-008–012, QA-014–015 | OPEN; affected product paths not modified in compared snapshots | Repair and rerun |

No formal integrated closure. Six findings have scoped fix evidence; nine still require remediation/investigation or a blocked dependency gate.


## Phase III checkpoint — 2026-12-10

Pinned Core d8b51c61a28e6f58e5f072f030ce88c5c36819f3, UI 40b8313ec23bb4c055c3664c2d47e1d157bd155d, Deployment 2fd76dc325ab4c38d8412b24ed81b9e61514d2a6. No integrated candidate.

| ID | Scoped result at inspected refs | Remaining gate |
|---|---|---|
| QA-001 | PASS — previous independent harness and matching bridge blob; UI CI 48551140910 regression pass | Real Qt timeout/reconnect |
| QA-002 | PASS — same exact bridge blob and regression evidence | Real Qt malformed transport |
| QA-003 | PASS prior independent extracted request test; inspect latest source still rejects malformed args | Rerun on full current source and integration |
| QA-004 | PASS prior independent unsafe path test; latest source retains reserved-device rejection | Full build/install manifest |
| QA-005 | FAIL/BLOCKED — reviewed source/requirements-windows.lock absent; Core CI 48552172733 failed pyminitouch resolution; installer skipped | Reviewed wheel strategy, locked build, installer |
| QA-006 | FAIL — local extracted HTTP handler test dispatched inert fake updater in synthetic installed path without .git; legacy apply still only guards sys.frozen | Agent 01 disable/route legacy endpoint in installed distribution and prove no unsigned archive route; real package reachability still untested |
| QA-007 | PASS — independent 100-poll previous harness; exact job-polling blob unchanged | Actual Qt/React load |
| QA-008 | PASS — locally executed excerpt rejects non-object, preserves invalid original on write and nested defaults | Full settings save/restart |
| QA-009 | PASS — locally executed excerpt returns empty safe view and refuses overwrite of invalid file | Full deck persistence/recovery |
| QA-010 | PASS — locally executed excerpt retains dirty/saved snapshots on negative ack and succeeds on retry | Actual backend save and close behavior |
| QA-011 | PASS — locally executed excerpt rejects float PID and accepts expected integer | Real supervisor readiness |
| QA-012 | PASS — locally executed excerpt rejects array PACKAGE.json with ValueError | Actual staged package |
| QA-013 | PASS — independently retrieved Deployment CI 48553030981: 17/17 each Windows PowerShell 5.1 and 7 | Actual installer hash, signature, timestamp |
| QA-014 | PASS within UI CI 48551140910 and matching deck-workspace blob; independent current snapshot rerun requested | Integrated UI persistence |
| QA-015 | FAIL — locally executed validate_package accepts synthetic stage without BUILD-MANIFEST.json | Trusted manifest/source identity and full extracted hash verification before activation |

Local excerpt tests 7 cases / 5 pass / 2 fail; not complete module execution. Full snapshot runner CI 48553808963 is separate evidence; see QA-TEST-EVIDENCE.md for its actual status. All scoped PASS results retain native/integration gates. No formal release closure.


### Windows snapshot confirmation (run 48553808963)

Independent rerun on full copied source files confirmed QA-001/002/003/004/007/008/009/010/011/012/014 PASS in scoped regressions. QA-013 independently validated in Agent 04 CI; separate QA harness passed in PowerShell 7, failed before assertions in 5.1 due to its own default parameter; harness corrected, not a product bug. QA-005 remains blocked and QA-006/015 are reproduced FAIL. Thus 12 scoped PASS, 3 unresolved release gates (5,6,15); all native/integration gates remain open. No formal closure based solely on separate snapshots. See QA-TEST-EVIDENCE.md for exact log and subsequent rerun.
