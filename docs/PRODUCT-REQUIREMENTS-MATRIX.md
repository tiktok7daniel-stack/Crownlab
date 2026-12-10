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
