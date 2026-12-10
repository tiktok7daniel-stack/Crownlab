# Crownlab 8.1.0 — independent QA initial review

Baseline: `865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb`, Core branch `codex/github-update-bootstrap`, Git tree `f1f1953f6e4339463a776808521f786055c5c7d4`. QA branch: `codex/independent-qa`. UI branch observed at `b7509fc7a60f36f70c952360e9c7d1530d56499f`; no UI changes imported.

## Evidence and scope

- [Baseline commit](https://github.com/tiktok7daniel-stack/Crownlab/commit/865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb)
- [CI run 48544247444](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48544247444): connector returned completed/success; job steps for exact checkout, manifest contract tests, npm build, source stage and browser smoke all succeeded. Lock proposal and installer build/upload were skipped. These are existing Core CI results, not independent test execution.
- Root has app, app.new, source, runtime, external and two backup directories. Root PACKAGE.json identifies 8.0.0-dev / fd659a5, while source/src/version.py identifies 8.1.0. Do not treat repository root package as the new candidate. No legacy directory removed.
- Fresh build path: .github/workflows/crownlab-source-build.yml -> source/scripts/build_source_candidate.py -> source/scripts/installer/Crownlab.iss. Stage uses committed source plus rebuilt web/dist, not the existing root app. Installer points to Crownlab.exe; launcher source expects app/src/main.py and runtime/python/pythonw.exe.
- Bridge: source/web/src/lib/bridge.ts -> Qt WebChannel cf -> source/src/qt_ui/web/bridge.py -> source/src/qt_ui/web/api.py and explicit window actions. Browser preview instead uses source/scripts/web_bridge_server.py on loopback; not equivalent to real Qt. MuMu actions dispatched in _start_mumu and selection in _select_emulator, persistence via store callback.
- Update: React bridge update_apply -> royale.updater; a separate legacy source updater exists at source/src/updater.py. Full reachability and compatibility of that legacy path have not been established.
- The source/requirements-windows.lock file was absent from the source directory listing at baseline; build-installer explicitly requires it. This is a gate, not evidence that a later branch lacks the lock.
- Existing source/tests and source/scripts/test_* suites include bridge, updater, setup, startup and manifest tests. This review adds isolated negative cases rather than replacing them.

## Status

| Area | Status | Evidence |
|---|---|---|
| Baseline identity | PASS | Exact commit fetched from Core ref |
| Core source-stage and browser smoke | PASS | Existing CI job steps, exact baseline |
| Independent static review | PARTIAL | Selected paths read; full repository inventory and all code paths not reviewed |
| Windows runtime, installer, real Qt and MuMu | BLOCKED | No installed candidate or Windows/MuMu execution environment |
| Independent local synthetic verifier | PASS | 9/9, exact QA blobs |
| Independent isolated bridge and path regressions | FAIL | 1/5 passed, 4/5 failed (reserved path test has three failing subcases); full product checkout still NOT TESTED |
| Dependency vulnerability scan and signing | NOT TESTED | No resolved runtime lock/artifact or signing evidence |
| Performance and stress | NOT TESTED | No live process or load measurements |
| Release readiness | BLOCKED | Real runtime, signed installer, update/rollback and defect closure required |

See QA-BUG-REGISTER.md, QA-SECURITY-REVIEW.md, QA-INTEGRATION-HANDOFF.md and source/scripts/qa/README.md. This is an initial scoped audit, not a claim of exhaustive repository review.

Local evidence is recorded in QA-TEST-EVIDENCE.md. The TypeScript file and harness matched their Git blob IDs. Python product functions were manually copied from the baseline into minimal isolated modules; the test file and verifier/unit test files matched their Git blob IDs. Neither these results nor the existing CI constitute actual Windows/Qt/MuMu acceptance.

## Phase II — pinned review and independent rerun

- Core: 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb (unchanged); UI: 4ce7727671559b1c90139b37827c114351298438; Deployment: ba24a7c180224adf2c213fab2bcc1d9d2e9fa891; previous QA: 9604aaf99b75f8781bb4968b9bb21575b0b05825.
- Compare to Core baseline: UI 12 commits / 10 changed paths, Deployment 15 commits / 9 paths, prior QA 2 commits / 11 paths. No pairwise changed-path intersections at these snapshots. Actual merge and semantic integration NOT TESTED; no merge performed.
- UI bridge.ts and use-job.ts blob IDs match baseline. QA-001 through QA-004 reproduced again on prior local fixtures; QA-005 remains open, QA-006 reachability and QA-007 runtime overlap unresolved. No closure without evidence.
- Phase II examined settings merge/save, deck persistence, startup relay, supervisor/update transaction, MuMu display validation, UI storage and all four deployment scripts. Additional eight Python and five Node cases executed locally: 6 PASS, 7 FAIL (including Python errors). Four old failed cases remain open. See QA-TEST-EVIDENCE.md.
- QA-013 static FAIL: deployment verifier source malformed. PowerShell parser/runtime NOT TESTED. The new central runner and PowerShell harness are supplied, not executed on a full integrated checkout.
- Review remains PARTIAL; installed candidate, Windows/MuMu, signing, resolved dependency scan, performance and full integration BLOCKED/NOT TESTED. Release BLOCKED. See QA-PHASE2-DEPLOYMENT-REVIEW.md and QA-PHASE2-ACCEPTANCE.md.

### Phase II signing and artifact follow-up

Additional five isolated tests: 4 PASS, 1 FAIL (QA-015). The Ed25519 validation function accepted a valid synthetic signature and rejected signed noncanonical, wrong-repository and boolean-size metadata. It did not use an owner private key or actual release assets. The staged package acceptance function did not reject a fixture without BUILD-MANIFEST.json. Phase II new total is now 18 cases: 10 PASS / 8 FAIL. Combined Phase I rerun plus Phase II: 32 top-level cases, 20 PASS / 12 FAIL/error. Static deployment finding is separate.

Release listing inspected: visible review drafts review-8.1.0-48533595462-1, review-8.1.0-48524922887-1, review-8.1.0-48521988272-1 each list Crownlab-Setup.exe plus .sha256; no signed metadata assets in those listed drafts. No workflow_dispatch runs returned for pinned Core SHA. No installer independently matched to that SHA was verified, and no older draft downloaded or executed. New issue and evidence documented below in QA-BUG-REGISTER.md and QA-TEST-EVIDENCE.md.

## Phase II latest-fix checkpoint

Core 8a1b8dd12059366bb6cee11f7784c1ca1851c13f; UI 4a022c5e35f56a90682428aadad688a5cb2faafd; Deployment f93e53bd904158569e86e2a7fddae14c4fcfcbfd. Relative to initial baseline, changed paths were 6, 32, 13, and 18 for prior QA snapshot; no pairwise overlap. This was path comparison, not a merge or semantic conflict proof.

- Independent rerun on repaired Core: original Python regressions 2/2 PASS (isolated copied functions). Repaired UI: previous bridge harness 3/3 PASS on exact new blob; new polling harness 3/3 PASS on exact new blob. QA-001–004 and QA-007 have scoped fix evidence.
- Agent 04 corrected QA-013. CI run 48547735509 succeeded on Windows Server 2022 at 5416d184266347c889c098ebdbc0b52e49dedb2c, 17/17 in each PowerShell shell. Verified raw log and equality of all four tool blobs and test harness at latest Deployment ref; subsequent four commits only changed documentation. This is verified Agent 04 CI evidence, not an independent Windows run.
- Core run 48548686245 failed in Resolve Windows wheel hashes (proposal only): pure-python-adb no matching distribution. Exact checkout, manifest tests, frontend build, source stage and browser smoke succeeded; lock artifact and installer skipped. source/requirements-windows.lock remains absent. QA-005 remains blocked.
- Phase II now added 21 local top-level cases: 13 PASS, 8 FAIL/error on their pinned source snapshots. Earlier Phase I rerun has separate before/after evidence; do not aggregate into an integrated run. Agent 04 CI counts are separate.
- Current release gate remains BLOCKED: no exact integrated installer, actual Windows GUI, live MuMu, signed update or rollback, full dependency and secret review or measured runtime performance. See latest appendices in other reports. No further branch mutation outside QA.
