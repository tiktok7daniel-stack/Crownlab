# Integrated candidate acceptance — Phase II

The QA runner is deliberately separate from production workflows. It expects a clean, pinned integrated checkout containing the QA, UI and Deployment files. The integration owner must create that candidate; Agent 03 does not merge branches.

## Reproducible commands

From the repository root, on Windows or a Windows GitHub Actions runner, with Python 3.11+ and the project's supported Node/TypeScript toolchain:

```powershell
git rev-parse HEAD
npm --prefix source/web ci
python source/scripts/qa/run_acceptance.py --commit <FULL-INTEGRATED-SHA> --report "$env:RUNNER_TEMP/crownlab-qa.json"
```

With a fresh, isolated installed candidate and manifest retained from independently trusted build artifacts, use a new report path and add:

```powershell
--installed C:/QA/installed --expected-manifest C:/QA/trusted/BUILD-MANIFEST.json --version 8.1.0
```

The supplied manifest must be from the exact candidate build; do not copy it out of the installation for use as its own expected value. No real installer execution is performed by this command. Runner exit 1 covers any failed or blocked automated check, and the JSON always marks release readiness BLOCKED until manual evidence is reviewed separately. Use the existing Core build/test workflow for dependency installation and artifact production; publish the QA JSON as a review artifact only. Do not enable stable release or auto-apply. No workflow or production files changed here.

## Manual acceptance gates, all still open

- Git integration: check actual merged tree and its commit, review conflicts and semantic changes, run existing and independent suites against that candidate. Path overlap comparison is not a real merge.
- Signed update: validate independently trusted signer, timestamp, package hash and version/commit; reject wrong signer/hash, unsigned release, downgrade and failed health.
- Real Windows: install to new disposable path, verify manifest before first start, observe startup readiness and duplicate launch, graceful shutdown, process cleanup and crash recovery.
- Real MuMu: use disposable emulator without game access; Android 12 and 15, absent/invalid path, multiple devices, reconnect, display failure/rollback, persistence.
- Settings: capture synthetic fixture state before upgrade, after upgrade, and after failure/rollback; check saved state and data hashes independently.
- Performance: record startup time and actual CPU/RSS/process counts with machine context, repeated close/reopen and polling under controlled load.
- Security: run reviewed dependency vulnerability and redacted secret scans, retain only safe results; verify signed artifact and trust chain independently.

Run PowerShell fixture tests directly with `powershell -NoProfile -NonInteractive -File source/scripts/qa/deployment-contract.ps1`. No execution-policy bypass required; use authorized script execution policy. The harness parses all four scripts and uses only temporary synthetic files. It does not test real Authenticode or actual Windows hardware compatibility. The central runner and PowerShell harness have not yet been executed on a full integrated checkout.

Signing follow-up: install the reviewed test dependency cryptography in the isolated QA Python environment (use the approved lock; no unreviewed runtime dependency substitution). The runner includes test_signed_acceptance_edges.py, which creates ephemeral synthetic signing keys. The new QA-015 gate additionally requires an authenticated build manifest and extracted inventory comparison before activation. Do not equate signed metadata tests with the actual installer authenticity gate.


## Superseding Phase III protocol

See QA-PHASE3-ACCEPTANCE.md for the expanded integrated runner, pinned separate-ref Windows CI, no-artifact evidence path, signed installer gate, fault matrix and native performance measurement. Phase II history above is retained; no integrated release accepted.
