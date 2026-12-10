# Crownlab 8.1.0 — deployment readiness
Date: 2026-12-10. Branch: codex/deployment-readiness. Baseline: 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb (verified core head). Status: OPEN / NOT RELEASED.

Evidence: [core commit](https://github.com/tiktok7daniel-stack/Crownlab/commit/865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb), [source review](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48544247444), FINAL-ACCEPTANCE-REPORT.md, README.md, source/src/version.py, source/src/settings.py, source/scripts/build_source_candidate.py. Review succeeded for exact source, manifest contracts, npm build, staging and browser smoke. Lock resolution and installer build/retention skipped. No Windows host here.

| Requirement | Evidence / proposed gate |
|---|---|
| OS and architecture | Windows 11 x64 proposed acceptance target, not a certified support range; Windows 10 and ARM64 require separate tests. |
| Python | Fresh package must contain runtime/python/python.exe and pythonw.exe; exact runtime version and dependencies from reviewed Windows lock and BUILD-MANIFEST.json. Historical external engines may need 3.11/3.12; not automatically shipped. |
| VC++ | x64 supported v14 redistributable at least as recent as compiler; exact compiler/version pending manifest. |
| Qt/WebEngine | PySide6 required by seal(); confirm lock and actual import, renderer and GUI startup. |
| RAM / CPU | MuMu vendor 4 GiB, four cores, i5-7500 class, VT; proposed combined planning floor 8 GiB, 16 GiB recommended, not measured. |
| Storage | Vendor 2 GB install disk, 1.5 GB system disk; provisionally 20 GiB free for Crownlab review, measure real installer + unpacked payload + rollback and emulator data before approving. |
| GPU | Vendor DirectX 11 or OpenGL 4.x; verify actual renderer. |
| Android | Vendor MuMu 6 supports Android 15 and 12; Crownlab compatibility NOT TESTED. |
| VT / Hyper-V | Check firmware VT, hypervisor state and official version-specific vendor guidance; no automatic disabling. |
| ADB | Discover vendor executable; inspect actual version and connection separately in authorized tests. |
| Privileges | Standard user for checks; installer elevation only if actual installer requires it. |
| Install path | Use actual installer-selected root. Do not infer from historical PACKAGE.json; confirm active version path and uninstaller with Agent 01. |
| User data | source/src/settings.py: %USERPROFILE%/.CoC_Bot/settings/<id>.json. README also lists sessions, decks, favorites and models under .CoC_Bot. Sensitive data stays local. |
| Internet | HTTPS for authorized private release access and vendor downloads; offline startup and proxy behavior require acceptance. |
| External assets | Fresh-source stages external={} and records unbundled gitlinks; do not promise historical bundles or Java/CRForge availability. |

Read-only tool: source/scripts/deployment/check-windows-environment.ps1. PASS on individual inventory checks is not operational acceptance; exit 1 = review/unknown; 2 = failed check. Tools are authored but not executed on Windows.

Official references: https://www.mumuplayer.com/help/win/minimum-system-request-mumu-windows.html ; https://www.mumuplayer.com/help/win/how-to-upgrade-mumuplayer.html ; https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170 .

Acceptance requires approved exact Windows build, reviewed lock, signed candidate, real GUI startup and QA results. No auto_apply or stable approval.

## Phase 2 actual Windows CI
https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48547735509 — Windows Server 2022, exact tested commit 5416d184266347c889c098ebdbc0b52e49dedb2c. Windows PowerShell 5.1.20348.5773: 17 passed, 0 failed. PowerShell 7.6.10: 17 passed, 0 failed. Both job steps and overall run SUCCESS. Tests are synthetic and isolated; no desktop Windows 11, production certificate, real installer, MuMu, or actual migration tested. Preflight intentionally returned unknown for unverified prerequisites. Details in docs/deployment/PHASE2-TEST-EVIDENCE.md.

## Phase III — prepared delivery and recovery
Added review-delivery.ps1 (local plan, owner-approved private draft upload/download), diagnose-crownlab.ps1 (redacted read-only diagnostic), invoke-stage-acceptance.ps1 (explicit disposable VM stage mode), and test-phase3.ps1. See docs/deployment/PRIVATE-REVIEW-DELIVERY.md, DIAGNOSTICS-RECOVERY.md and PHASE3-ACCEPTANCE-LAB.md. Core d8b51c61a28e6f58e5f072f030ce88c5c36819f3 was inspected; runtime lock absent at that snapshot. No new installer verified, no tag/draft created, no production release. Windows fixture CI requested by branch push; outcome pending evidence. Full installation/update/recovery acceptance remains BLOCKED.

### Phase III execution checkpoint
Windows CI [48553923232](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48553923232) completed SUCCESS (17 existing + 25 new tests per shell). Final checkpoint [48554315278](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48554315278), SHA 45b1374a53b0030fb21a15f6a9d6f2bae8314ad6: raw logs 17 existing + 30 new PASS per shell, all four steps success; run API at recording completed/success. See deployment/PHASE3-TEST-EVIDENCE.md. Synthetic CLI, diagnostic, lab and recovery-copy tests only. Core run 48552172733 failed pyminitouch wheel resolution; fresh installer skipped. No real transfer or installer acceptance. RELEASE BLOCKED.
