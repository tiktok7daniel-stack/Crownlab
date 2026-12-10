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
