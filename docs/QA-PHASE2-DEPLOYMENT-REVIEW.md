# Agent 04 independent deployment review — Phase II

Pinned deployment commit: ba24a7c180224adf2c213fab2bcc1d9d2e9fa891. All four scripts fetched at that SHA; no modification to Agent 04 branch.

| Tool | Static review | Runtime |
|---|---|---|
| check-windows-environment.ps1 | Read-only CIM, explicitly provisional resource thresholds, no ADB invocation, no graphics/network claims. File existence checks only leaf reparse attribute; not a trust or ancestor check. Exit 1 for UNKNOWN/REVIEW, 2 for FAIL, 0 only if all checks resolved (some are always UNKNOWN by design). | NOT TESTED |
| verify-installer.ps1 | FAIL, QA-013. The pinned source has an unterminated ValidatePattern argument in line 3 and a duplicated body after line 17. Both contents and raw fetch agree. Do not use this revision to approve any installer. | BLOCKED: no PowerShell or installer |
| get-install-report.ps1 | SafePath checks ancestors for reparse points, caps metadata sizes, reports invalid activation pointer, and exports only restricted identity fields and presence indicators. No comparison to an independently expected version/commit; correctly labeled inventory rather than cryptographic proof. | NOT TESTED |
| backup-selected-settings.ps1 | Preview default, allowlist, fixed local drive, destination outside source, no overwrite, ACL checks, CreateNew, and source/target hash comparison. Copy may be partial after interruption; do not treat partial output as successful backup. A fixed local drive is not proof of no cloud synchronization; choose a nonsynced private folder. No restore routine validated. | NOT TESTED |

## Handoff to Agent 04

Fix QA-013 first; keep one parameter block with a strict expected signer thumbprint pattern, one execution body, hash recheck, valid Authenticode and timestamp gate, and explicit unsigned-review semantics. Use PowerShell Parser.ParseFile on all four scripts and execute the isolated tests in source/scripts/qa/deployment-contract.ps1 on Windows. Do not suppress parse errors. Test wrong hash, wrong signer, unsigned release rejection, signed/timestamped candidate, malformed pointer, backup preview, allowlist, ACL rejection, partial-copy failure and privacy. No real settings or actual installer execution is needed for the synthetic fixture subset.

The parser/fixture harness was added but cannot be run in the current Linux session (PowerShell unavailable). No claim that signatures or backup ACLs actually passed.

## Latest-fix checkpoint (supersedes initial QA-013 status)

Deployment f93e53bd904158569e86e2a7fddae14c4fcfcbfd. verify-installer.ps1 parameter block corrected and duplicate removed; ancestor reparse checks added; backup now allowlists royale_decks.json. Independently fetched Actions run [48547735509](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48547735509), job 149156248619: completed success at 5416d184266347c889c098ebdbc0b52e49dedb2c. Raw lines: RESULT: 17 passed, 0 failed; PowerShell 5.1.20348.5773 and RESULT: 17 passed, 0 failed; PowerShell 7.6.10. Exact Git blob equality confirmed for all four scripts and test-deployment-tools.ps1 between tested SHA and latest head; only documentation changed between them. The scoped defect is corrected with Windows fixture evidence. No actual signed installer or real settings restored, and the independent deployment-contract.ps1 has not been run on Windows.
