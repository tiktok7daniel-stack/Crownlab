# Phase III — executable Windows acceptance lab (no release approval)

Use a disposable Windows 11 x64 VM snapshot, a fresh standard local account with no real Crownlab data, no shared/synced host folders, private network restricted to authorized review assets, no game access. Confirm the snapshot can be reverted. Do NOT set USERPROFILE on a real machine to simulate isolation: Windows APIs may use the actual account profile. Keep test credentials synthetic; no production signing keys in VM.

Pin source and installer hashes/version, independently trusted manifest SHA, authorized signer. Agent 01 supplies exact integrated commit, build evidence and supported rollback/update mechanism; Agent 03 independently runs source/scripts/qa/run_acceptance.py and verify_candidate.py from that same integrated checkout. Phase III stage runner uses a unique target and does not launch/modify existing install. It verifies hash and Authenticode before any execute; explicit unsigned-review only. It reports manifest hash and presence but not full installed-tree integrity.

```powershell
$lab = @{
 CandidateDirectory='C:\QA\candidate'
 LabParent='C:\QA'
 Commit='<FULL_INTEGRATED_SHA>'
 Version='8.1.0'
 InstallerSha256='<TRUSTED_INSTALLER_SHA256>'
 ManifestSha256='<TRUSTED_MANIFEST_SHA256>'
 ExpectedSignerThumbprint='<APPROVED_SIGNER_THUMBPRINT>'
}
& .\source\scripts\deployment\invoke-stage-acceptance.ps1 @lab
& .\source\scripts\deployment\invoke-stage-acceptance.ps1 @lab -Execute -DisposableVmConfirmed
```

Use -ReviewUnsigned only with explicit owner approval and omit signer parameter for an intentionally unsigned review. Keep lab directory and log private. In case of timeout do not assume installer stopped; revert disposable snapshot before retry. Agent 03 checks full file inventory against independently trusted manifest (before first launch). Stage-only install suppresses shortcut/uninstall registration by design; it is not Clean Installation acceptance.

## Actual desktop scenarios

Record each in a fresh evidence copy with exact commit, version, SHA-256, OS/build, command/operation, sanitized result and PASS/FAIL/BLOCKED/NOT TESTED. Do not mark PASS just because a plan ran.

| ID | Scenario / procedure | Required observable evidence |
|---|---|---|
| W01 | Clean installation: from disposable snapshot, run approved signed installer normally with new empty target, standard account; do not accept unexpected elevation. | Installer exit 0, real uninstall entry/shortcut, independent inventory and identity PASS. |
| W02 | First launch: use shortcut, observe actual GUI, supervisor, readiness marker and close normally, relaunch. | Visible nonblank UI, known process identity, clean shutdown and no duplicate; Agent 03 tests Qt. |
| W03 | Existing installation: after W01, rerun installer with same nonempty target; cancel/refuse; keep original. | Refusal or documented supported upgrade only, original manifest/data unchanged; no overwrite. |
| W04 | Settings migration: prior known-good verified installer on fresh snapshot, create synthetic settings through real UI, close; backup selected JSON with backup tool; record local hashes and expected fields. | After approved update verify settings/decks semantically and compare hashes where format unchanged; preserve backup, no real profile. |
| W05 | Version detection: get-install-report and diagnose with expected commit/version, then verify exact manifest. | Full SHA matches active version; mismatch rejected in negative test. |
| W06 | Signed update: two owner-approved signed versions in authorized test channel with trusted Ed25519 metadata and Authenticode; use actual updater only if Agent 01 enables isolated review path without weakening trust. | Signature, identity, digest and full extracted-tree validation, no downgrade; test invalid signature in fixtures, never corrupt production release. |
| W07 | Download verification: separate reviewer session uses review-delivery Download mode and trusted hashes, verify signer. | Bytes match independent values, correct tag/draft, invalid hash fails before execution. |
| W08 | Automatic restart: apply approved signed update from actual UI in disposable VM. | Old process cleanly exits, new verified version starts and reports readiness, no duplicate; state survives. |
| W09 | Failed update recovery: use Agent 01/03 injected failure fixture or disposable network interruption before activation; no arbitrary process killing. | Prior trusted version stays active, journal and settings consistent, failed candidate not falsely reported ready. |
| W10 | Rollback: supported rollback path with known-good signed previous package, or revert VM for isolation only (VM revert is not app rollback proof). | Actual app rollback pointer/version and verified previous payload, UI starts, synthetic data preserved. |
| W11 | Uninstall/reinstall: use registered uninstaller only on disposable account, document intended settings retention; then install verified candidate again. | Actual uninstall entry removed, expected settings policy observed, no unrelated file changes, new launch succeeds. |

For W04, seed synthetic account/deck names via actual application or supported test fixture; do not invent schema for production settings. Save JSON privately only. For W09/W10 no signed update route or supported rollback yet means BLOCKED, never manually edit journal/pointer to manufacture PASS. MuMu Android 12/15 dedicated test instance belongs to Agent 01/03, no game access.

## Evidence format

Create a private file from this schema; only share redacted fields, no raw logs/settings, paths, PIDs, or account names:
```json
{"commit":"<full sha>","version":"8.1.0","installerSha256":"<sha256>","osBuild":"<build>","cases":[{"id":"W01","status":"NOT TESTED","evidence":"<redacted evidence reference>"}],"releaseReadiness":"BLOCKED"}
```

All W01–W11 are NOT TESTED at authoring. Stage execution also NOT TESTED. No actual installer, signing, migration, update or uninstall was executed by Agent 04. Windows CI synthetic fixtures test tool contracts only.

## Synthetic lab folder and recovery-copy gate

Run `new-acceptance-lab.ps1 -Parent C:/QA -Commit <FULL_SHA> -Version 8.1.0 -InstallerSha256 <SHA256> -ManifestSha256 <SHA256> -Execute` inside the disposable VM to create a unique local lab, four synthetic JSON fixtures, a fixture-hash manifest, and an 11-case evidence file premarked NOT TESTED. It does not create the VM or write the app profile. Fixtures test copying/diagnostics, not application migration schema; seed actual W04 data through the real app. Use `verify-recovery-copy.ps1 -CopyRoot <BACKUP_OR_RESTORED_COPY> -ExpectedHashManifest <INDEPENDENT_HASH_MANIFEST> -ExpectedManifestSha256 <TRUSTED_HASH>` to verify the selected bytes without restoring anything. For actual recovery generate and retain an independently trusted manifest before change; no live profile is ever modified by this verifier. All resulting paths/fixture hashes remain local until sanitized.
