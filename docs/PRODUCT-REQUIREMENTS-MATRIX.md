# Requirements traceability — open baseline
Source: Agent 04 assignment and FINAL-ACCEPTANCE-REPORT.md at 865b34d. No independent live acceptance claimed. Branch A1=codex/github-update-bootstrap; A2=codex/ui-completion; A3=codex/independent-qa (branch exists, evidence pending); A4=codex/deployment-readiness. Owners proposed by assignment; cross-team coordination required.

| ID | Requirement | Owner/branch | Status | Acceptance evidence | Dependencies/blocker |
|---|---|---|---|---|---|
| R-01 | Setup | A1/A2 | PARTIAL | baseline report | real desktop + QA |
| R-02 | MuMu integration | A1 | PARTIAL | implementation/fixtures | real Windows |
| R-03 | Android device | A1 | NOT TESTED | none live | Android 12/15 |
| R-04 | Display and root | A1/A2 | PARTIAL | fixtures only | vendor compatibility |
| R-05 | Automatic setup | A1 | PARTIAL | guided flow | supported vendor interface |
| R-06 | Play | A2 | NOT ACCEPTED | no current QA | UI acceptance |
| R-07 | Deck | A2 | NOT ACCEPTED | historical README | current persistence QA |
| R-08 | Hero | A2 | NOT ACCEPTED | none | UI QA |
| R-09 | Evolution | A2 | NOT ACCEPTED | none | UI QA |
| R-10 | Evo or Hero | A2 | NOT ACCEPTED | none | UI QA |
| R-11 | Compact window | A2 | NOT ACCEPTED | none | visual QA |
| R-12 | Supervisor | A1 | FAIL historic / fix pending | baseline report | installed startup |
| R-13 | Settings | A1/A2 | PARTIAL | settings.py | migration QA |
| R-14 | Windows installation | A1/A4 | BLOCKED | source CI only | reviewed lock + new installer |
| R-15 | Automatic updates | A1 | PARTIAL | isolated tests | signed two-version restart |
| R-16 | Recovery | A1/A4 | PARTIAL | isolated transaction tests | live rollback |
| R-17 | Final release | A4/A1/A3 | BLOCKED | failed retention | owner approval, signing, QA |

## Phase 2 — evidence refresh
Pinned Core 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb; UI 4ce7727671559b1c90139b37827c114351298438; QA 9604aaf99b75f8781bb4968b9bb21575b0b05825. These branches are separate, not integrated. Source CI run 48544247444 succeeded (manifest tests, web build, staging, browser smoke; installer/lock skipped). QA evidence 14 cases: 10 pass, 4 fail; UI isolated deck workspace 5 pass. Neither is live Windows acceptance.
| Requirements | Revised evidence/status | Blocker |
|---|---|---|
| R-01–05 | UI code committed; PARTIAL, no device tests | QA-001/002/003 bridge; native setup/readiness, vendor support |
| R-06–10 | UI implementation on separate branch; deck pure logic 5/5 only | full compile, rendered/native QA, persistence, QA-001/002/007 |
| R-11 | Compact implementation committed; not accepted | native geometry and error response |
| R-12 | Historic failure, not accepted | actual installed startup and supervised exit |
| R-13 | Global/account/deck paths verified from source; synthetic backup test pending final evidence | schema migration and real restoration |
| R-14 | BLOCKED | QA-004 Windows reserved paths, QA-005 absent lock, no fresh installer |
| R-15–16 | PARTIAL / security gate | QA-006 legacy update reachability and real signed two-version rollback |
| R-17 | BLOCKED | QA high defects, reviewed lock, signed installer, owner storage/permission approval and actual download |
QA-001/002/003/004 reproduced; QA-005 lock absent; QA-006/007 investigate reachability/runtime. Agent 01 owns 003/004/005/006; Agent 02 owns 001/002/007. No fix is claimed by Agent 04.

Final phase 2 checkpoint: UI advanced to 291ed42a77da80674d1bbdbd0163055145129c09; compare shows bridge.ts, app-state.tsx, use-job.ts, new job-polling.ts and bridge/job-polling tests. QA-001/002/007 remediation code/tests committed, not independently accepted; no push workflow runs returned for latest UI commit. Core and QA heads unchanged. R-13 selected backup fixture PASS 17/17 each PS version, real migration remains OPEN; R-14 and R-17 still BLOCKED. Windows CI https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48547735509 completed SUCCESS for deployment tools at 5416d184266347c889c098ebdbc0b52e49dedb2c; no change in product acceptance.
