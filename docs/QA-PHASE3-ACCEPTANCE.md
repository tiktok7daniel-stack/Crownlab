# Crownlab — Phase III integrated acceptance protocol

Status: BLOCKED. Independent snapshots are not an integrated candidate and do not authorize a release.

## Reproducible scope

Initial Phase III pinned Core d8b51c61a28e6f58e5f072f030ce88c5c36819f3, UI 40b8313ec23bb4c055c3664c2d47e1d157bd155d, Deployment 2fd76dc325ab4c38d8412b24ed81b9e61514d2a6. CI fetches QA at its exact workflow SHA. Read-only token, sparse detached checkouts, SHA-256 inventory of scoped files, new scratch directory, no merges, no installer execution, no artifact uploads. Latest refs may move; use full immutable commits and review diffs rather than implicitly changing tested identity. The split mode is deliberately not release acceptance.

Workflow: .github/workflows/crownlab-independent-qa.yml. The test-only cryptography 46.0.4 dependency is explicitly pinned in the isolated Windows runner; it is not a product lock or a provenance approval. Agent 01 owns production dependency review.

## Integrated candidate commands (integration owner only)

In a clean checkout containing Core, UI, Deployment and QA at a separately reviewed integrated commit, install approved test dependencies, then:

```powershell
npm --prefix source/web ci
Push-Location source/web
npx playwright install chromium
Pop-Location
python source/scripts/qa/run_acceptance.py --commit <40-hex-integrated-commit> --frontend --report C:/QA/reports/acceptance.json
```

With a signed installer and installed tree from a disposable lab, add:

```powershell
--installed C:/QA/installed --expected-manifest C:/QA/trusted/BUILD-MANIFEST.json --version 8.1.0 --installer C:/QA/trusted/Crownlab-Setup.exe --installer-sha256 <trusted-sha256> --signer-thumbprint <trusted-40-hex-thumbprint>
```

The expected manifest and hash/signer identity must be independently obtained from the approved build/release channel, not the installed folder or untrusted package. The runner compares the full installed inventory and runs Authenticode validation; it does not execute the installer, accept unsigned reviews as releases or activate updates. Report must be new and outside checkout. The runner returns nonzero for failed/blocked gates. Retain the report privately; do not attach real settings or secrets. Separate manual signoff remains required even if all automated checks pass.

## Acceptance matrix

| Gate | Required evidence | Owner |
|---|---|---|
| Immutable integrated source | exact commit, clean checkout, reviewed cross-agent conflicts, reproducible locked build | integration owner / Core |
| QA-001–015 | independently executed regressions, no unresolved HIGH, explicit risk disposition for other items | QA / relevant owner |
| Dependencies | reviewed hash-pinned Windows lock, verified wheel provenance and pip check, vulnerability review | Core |
| Visual and UI | full TypeScript/build, unit/browser and responsive tests, approved screenshot differences against reference, native Qt checks | UI |
| Package | signed/timestamped installer, independent expected manifest hash and every extracted file hash; verify before first launch | Deployment / QA |
| Update | trusted signed metadata and payload, no reachable legacy bypass; failure before/after download, staging, health, activation, journal write; verify previous pointer and data | Core / QA |
| Windows lifecycle | fresh disposable VM, actual startup-to-ready, normal close, duplicate launch, crash/restart, no orphan processes; repeat at least 10 cycles | QA / Deployment |
| Data | seed synthetic global/account/deck settings; hash before and after restart, failed save, corrupt file recovery, upgrade and rollback; original remains recoverable | Core / QA |
| Device | disposable MuMu Android 12/15, no game access; disconnect/reconnect, device identity, supported settings and failure restoration | Core / UI / QA |
| Performance | actual startup readiness, CPU/RSS/process-count time series; agree thresholds on same VM before acceptance; no sustained growth across cycles | QA |
| Release | independent signoff, owner approval, real evidence; no auto-apply or production release from this branch | owner |

## Fault matrix and safety

New test_phase3_faults.py exercises extracted product functions, synthetic files, injected ENOSPC, partial save acknowledgement, rollback at stage/health/pointer, post-activation journal interruption, 12 owned Python fixture child starts/stops, and the legacy route with an inert fake updater. These do not simulate actual OS exhaustion or execute application/installer/game. bridge-stress.mjs tests 100 concurrently outstanding calls and reversed/duplicate responses. Existing independent polling tests check 100 concurrent poll attempts, stale responses, bounded logs and recovery after rejection. UI tests include connection timeout/reconnect with fake Qt. Actual backend thread saturation, process crash/recovery and end-to-end UI disconnection remain real runtime gates.

Run the Windows observational helper only after verified isolated installation:

```powershell
powershell -NoProfile -File source/scripts/qa/measure-windows-runtime.ps1 -Executable C:/QA/installed/Crownlab.exe -ExpectedSha256 <trusted-exe-hash> -Report C:/QA/reports/runtime-01.json -Seconds 60 -DisposableVmConfirmed
```

It launches the explicitly selected hash-verified executable and samples observed process tree CPU/RSS/first window. First window is not supervisor readiness. Close the program normally; never use personal settings. Repeat manually with distinct report paths; record actual supervisor-ready evidence separately, use VM snapshots for deliberate crashes and full-disk simulation. CPU percent is estimated across logical CPUs; children missed between samples may be undercounted. No real measurement yet.

## Coordination

Agent 01: resolve current dependency gate and QA-006/015 before candidate integration; provide trusted manifest and installer identity. Agent 02: visual approvals and native bridge lifecycle. Agent 04: controlled staging, private delivery and signed installer verification. Agent 03: rerun on exact integrated candidate and collect real native evidence. Shared documents are the coordination channel; no direct agent messaging, branch merging or publishing is performed.
