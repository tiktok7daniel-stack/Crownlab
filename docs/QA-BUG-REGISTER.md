# Independent defect register — baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb

Severity is provisional until the exact candidate is retested.

| ID | Owner | Severity | Status | Evidence / location |
|---|---|---|---|---|
| QA-001 | Agent 02 (Bridge client) | HIGH | OPEN; reproduced locally | source/web/src/lib/bridge.ts, connect/call: waiting Map has no request timeout; missing Qt response leaves unresolved Promise and entry. |
| QA-002 | Agent 02 (Bridge client) | HIGH | OPEN; reproduced locally | bridge.ts, answered callback: deletes waiting entry then JSON.parse without catch; malformed reply throws and caller is never settled. |
| QA-003 | Agent 01 (Bridge server) | HIGH | OPEN; isolated excerpt reproduced | source/src/qt_ui/web/bridge.py, request: malformed JSON converted to []; zero-argument action can still dispatch. |
| QA-004 | Agent 01 (build) | MEDIUM | OPEN; isolated excerpt reproduced | source/scripts/build_source_candidate.py, safe_rel: checks traversal and colon, but not Windows reserved device names. |
| QA-005 | Agent 01 (release) | HIGH | OPEN; release gate | source/requirements-windows.lock absent at baseline; installer CI step requires reviewed lock and was skipped. |
| QA-006 | Agent 01 (legacy update) | HIGH | INVESTIGATE reachability | source/src/version.py and source/src/updater.py apply: legacy CoC_Bot branch archive, no signature verification or atomic transaction visible in this routine. Actual packaged UI route uses royale.updater; legacy reachability NOT TESTED. |
| QA-007 | Agent 02 (polling) | MEDIUM | INVESTIGATE runtime | source/web/src/lib/use-job.ts: 250 ms interval starts async polls without in-flight guard, generation check, or stale response filtering; slow response can overlap and overwrite newer state. |

## Reproduction and remediation

- QA-001: run bridge-regression.cjs, "missing reply" using synthetic silent Qt transport; require bounded timeout, rejection and pending entry cleanup (including connection timeout).
- QA-002: same script, malformed reply; require safe parse and rejection without an uncaught callback exception.
- QA-003: test_baseline_regressions.py feeds malformed JSON into the real extracted request method with a harmless fake action; require strict array validation before dispatch and exactly one error response. Test does not launch Qt or invoke actual actions.
- QA-004: same Python regression suite tests reserved Windows path components using the actual extracted safe_rel. Reject reserved device aliases and other invalid Windows characters before staging. Independently validate final artifact with verify_candidate.py.
- QA-005: inspect exact candidate tree and CI logs. Require reviewed committed lock, hash-verified wheel installation, pip check, actual installer artifact and installed manifest verification.
- QA-006: trace all imports/callers in packaged candidate. Remove or disable legacy updater from packaged entrypoints or route through the authenticated transactional updater; add isolated no-network contract tests proving legacy updates cannot bypass release trust. No live archive execution performed.
- QA-007: fake a slow job_poll (>250ms) and reorder responses, check monotonic sequence/job identity and bounded in-flight count. Require serialized/cancelable polling and stale response discard. Dedicated executable test for this finding not yet supplied.

No product fix made by QA. No tests marked PASS without recorded execution.

Executed isolated evidence: QA-001 returned pending instead of rejected; QA-002 threw from the signal callback; QA-003 dispatched the harmless action; QA-004 accepted all three reserved aliases. See QA-TEST-EVIDENCE.md.
