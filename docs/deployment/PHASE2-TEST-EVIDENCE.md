# Phase 2 Windows deployment tests — executed evidence

Runner: Windows Server 2022 hosted CI. Exact checked out SHA 5416d184266347c889c098ebdbc0b52e49dedb2c. All four deployment tools + test runner pinned in that SHA. No actual user settings or real installer opened. A harmless unsigned synthetic PE was compiled for verification tests; no PE execution. Tests modify/delete only their uniquely named fixture directories.

| Run | Evidence | Conclusion |
|---|---|---|
| 48547090848 | 15 passed / 2 failed per shell; parser error in verify-installer | FAILURE; negative cases could false-pass, not accepted |
| 48547263489 | 17/17 each shell; runner propagated expected child nonzero exit | FAILURE at workflow level; fixed |
| 48547386559 | 17/17 each shell including actual deck path fixture; same runner exit issue | FAILURE at workflow level; fixed |
| 48547735509 | 17/17 in Windows PowerShell 5.1.20348.5773, 17/17 in PowerShell 7.6.10; exact fetch and both regression steps passed | SUCCESS |

Final [run](https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48547735509), job 149156248619; raw logs report RESULT: 17 passed, 0 failed twice. Corrected parser, explicit expected error checks, fail closed parser gate, explicit exit 0 only after tests pass and cleanup. Other intermediate push-triggered runs not used as acceptance evidence.

Cases: parser, preflight JSON/unknown/nonzero, wrong hash, unsigned rejected for production, unsigned review status, reject directory, root identity, malformed metadata privacy, active version, invalid pointer, preview, reject traversal, reject duplicate, WhatIf, global/account/deck byte-for-byte backup, refuse overwrite, refuse shared destination ACL. No production signature-positive fixture, real Windows 11 GUI, real backup restoration, real installer, real device or update execution. Owner-level storage/permissions not changed. CI uses logs, no artifact upload. Acceptance of tools in this scope only; product release remains blocked.
