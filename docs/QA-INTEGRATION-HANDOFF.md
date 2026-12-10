# Agent 03 handoff — 8.1.0

Baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb. UI ref observed at b7509fc7a60f36f70c952360e9c7d1530d56499f. QA is independent, no merges or production release.

Agent 01: own QA-003, QA-004, QA-005, QA-006; supply exact candidate commit, reviewed lock, signed release metadata, installer and independent manifest artifact. Provide Windows evidence for clean install, readiness, duplicate launch, shutdown, crash, recovery, update and rollback; use disposable MuMu devices for setup/reconnect/display and persistence scenarios.

Agent 02: own QA-001, QA-002, QA-007; supply exact UI candidate commit. Demonstrate bounded Bridge calls, rejection on malformed reply, stale-response protection, error rendering and no false success; test actual Qt in addition to browser preview.

Agent 03: rerun the independent suite against a pinned integrated candidate, retain raw test output and record each finding closure. See source/scripts/qa/README.md for commands. Performance report: no measurements collected; capture real startup durations, CPU/RSS and process counts during idle, repeated setup and close/reopen, then compare against agreed limits. Stress and recovery tests need actual runtime evidence.

Gate: all HIGH/CRITICAL defects closed or formally rejected with evidence; independent regression tests and candidate verifier pass; authenticated install/update/rollback plus actual Windows/Qt/MuMu acceptance pass; no production enablement from source-build success alone. Overall readiness BLOCKED.

Ref checkpoint at evidence recording: Core `865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb`, UI `4ce7727671559b1c90139b37827c114351298438`. Any differences from the initial audited baseline require fresh validation; neither ref has been merged into QA. Local evidence is in QA-TEST-EVIDENCE.md. Performance acceptance and limitations are in QA-PERFORMANCE-REVIEW.md.

## Phase II handoff

Pinned Core 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb, UI 4ce7727671559b1c90139b37827c114351298438, Deployment ba24a7c180224adf2c213fab2bcc1d9d2e9fa891. No merge. No overlapping changed paths relative to baseline in these snapshots; integrated tree and runtime NOT TESTED.

Agent 01: QA-008–012 in addition to prior QA-003–006. Correct shape validation, blocking save acknowledgement, strict readiness PID and metadata errors. Retain user data during recovery. Provide signed candidate and trusted manifest for real acceptance.

Agent 02: QA-014 plus unchanged QA-001/002/007. Validate persisted draft/active deck shapes and ensure safe UI recovery; use exact new candidate for tests.

Agent 04: QA-013; see QA-PHASE2-DEPLOYMENT-REVIEW.md. Run deployment-contract.ps1 on authorized Windows and supply parser and fixture results. Do not treat preview or inventory as real acceptance.

Agent 03: centralized independent runner and instructions in QA-PHASE2-ACCEPTANCE.md. Red regressions intentionally remain red until responsible agents repair code. No production workflow or source modification by QA.

Additional Agent 01 gate QA-015: ensure source commit and independently trusted BUILD-MANIFEST.json are bound to verified release metadata and checked against the installed tree before activation, including negative test and rollback. Existing signature checks must remain intact. Central runner includes the new signed acceptance tests and requires cryptography from reviewed test dependencies.

### Latest-fix checkpoint

Core 8a1b8dd12059366bb6cee11f7784c1ca1851c13f: QA-003/004 passed isolated reruns. CI 48548686245 failed resolving pure-python-adb under binary-only Windows lock proposal. Prioritize QA-005 and QA-008–012/015; investigate QA-006. No installer approved.

UI 4a022c5e35f56a90682428aadad688a5cb2faafd: QA-001/002/007 scoped regression PASS. QA-014 remains open (deck storage validation). Retest all after integration with real Qt.

Deployment f93e53bd904158569e86e2a7fddae14c4fcfcbfd: QA-013 corrected and CI evidence verified; all four scripts and tests unchanged since CI-tested 5416d184266347c889c098ebdbc0b52e49dedb2c. Real installer signature acceptance still pending.

QA: job-polling-regression.mjs added to central runner; do not treat scoped fixes as integrated release closure. Integrator must pin exact candidate and execute the central runner plus manual gates.


## Phase III handoff

Pinned Core d8b51c61a28e6f58e5f072f030ce88c5c36819f3, UI 40b8313ec23bb4c055c3664c2d47e1d157bd155d, Deployment 2fd76dc325ab4c38d8412b24ed81b9e61514d2a6. New QA-only workflow .github/workflows/crownlab-independent-qa.yml, first executable validated scratch assembly run 48553808963; no artifact uploads, no production workflows changed, no merge. See QA-PHASE3-ACCEPTANCE.md.

Agent 01 priority: QA-005 (pyminitouch wheel resolution; reviewed lock still absent at pin), QA-006 (actual legacy HTTP route dispatched inert stub in packaged-shaped fixture), QA-015 (staged package still accepts missing manifest). Supply a verified lock and trusted signed package plus separately retained build manifest. QA-008–012 passed local scoped tests; prove actual save, close, recovery and readiness.
Agent 02: latest UI snapshot matches tested Bridge/Polling/Deck storage blobs. Complete visual approval, real Qt and integrated lifecycle. Agent 04: repeat staged installer verification on actual candidate, retain private evidence and trusted signer/hash, no production publication. Agent 03: rerun on immutable integrated commit; synthetic fault injection never substitutes for real Windows/installer/rollback gates. Use shared report for coordination; no direct agent messaging tool.


Completed independent Windows snapshot run 48553808963 confirms 12 scoped PASS and 3 open release gates (QA-005,006,015). Core suites 33/33; independent 43/45; UI 26/26 unit and 28/28 browser. Independent PS5.1 harness default evaluation fixed; subsequent runner also executes latest Deployment Phase III fixture suite. Latest observed UI e86c65de96dcb5ef0d58b007dfd0de3f6a7285bc and Deployment 792d77d2280805469a24a403bd9cd19a938f18ac pinned in b381d3dfb28fbef2948e59833b3057dfbb6c5e69; CI 48554888088 in progress when recorded. No production release; Agent 01 and integration owner must supply integrated SHA, approved lock and signed candidate.
