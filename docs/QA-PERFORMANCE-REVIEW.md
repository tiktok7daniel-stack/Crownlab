# Performance and stability review — initial scope

Baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb. No live performance measurements; status NOT TESTED.

Static risks: source/web/src/lib/use-job.ts uses 250 ms async polling without a visible in-flight guard, which can overlap during slow responses (QA-007). source/web/src/lib/bridge.ts can leave unanswered requests pending (QA-001). source/src/qt_ui/web/bridge.py creates a daemon thread per api.CALLS request; concurrency bounds and shutdown behavior need validation. These are potential causes, not measured resource leaks.

For final acceptance record actual startup-to-ready duration, idle CPU/RSS and process count, repeated setup/reconnect and close/reopen, load test pending bridge calls, and verify process cleanup after normal and abnormal termination. Retain machine configuration, exact commit and time-series data; establish thresholds before deciding PASS. Do not mix synthetic bridge timings with Windows runtime performance.

## Phase II

UI polling and bridge source blobs unchanged at 4ce7727671559b1c90139b37827c114351298438; QA-001/007 risks remain. New UI Setup uses in-flight and scope guards around setup_check; this is static evidence of a control, not a measured runtime result. The synthetic suites were timed only as test execution, not startup, CPU, RSS or load performance. Actual process supervision, child cleanup, performance and stress remain NOT TESTED. See QA-PHASE2-ACCEPTANCE.md for real runtime gate.

### Latest-fix checkpoint

Independent synthetic polling test at 4a022c5e35f56a90682428aadad688a5cb2faafd: 100 concurrent poll attempts while one request pending produced exactly one transport call, recovery after rejection succeeded, stale job reply ignored and log bounded to 300 events. 3/3 passed. This closes the isolated polling contract gap only; actual process and UI load, Qt performance, CPU, RSS and startup timing remain NOT TESTED.


## Phase III stress and recovery

Added source/tests/qa_independent/test_phase3_faults.py and source/scripts/qa/bridge-stress.mjs: corruption recovery, explicit failed save and retry, ENOSPC injected at replace, interrupted stage/health/activation, committed pointer with failed journal, synthetic child lifecycle and 100 reordered bridge requests. Existing polling and bridge tests exercise concurrent polling and handshake recovery. The tests use temporary synthetic files and owned Python child processes, not the installed program. See exact CI evidence before marking PASS.

Added source/scripts/qa/measure-windows-runtime.ps1, opt-in hash-verified launch in disposable VM, CPU estimates, aggregate working set, process count and first-window latency. First window is not supervisor-ready time; separately record real readiness log and close/reopen/crash outcomes. No real measurements collected. Actual process tree cleanup, OS storage exhaustion, update rollback and startup/CPU/RAM under native load remain NOT TESTED. Thresholds to be agreed on fixed VM configuration before acceptance.


Windows independent run 48553808963: eight of nine Phase III Python fault tests passed, including repeated 12 fixture child lifecycle, rollback/pointer faults, settings ENOSPC and partial-save retry. The ninth is the intentionally red QA-006 contract. Concurrent bridge stress 100 reversed/duplicate responses passed, polling stress three cases passed. Added further explicit synthetic crash/restart and existing active pointer rollback cases after this run; later CI required. Native startup/CPU/RAM remains NOT TESTED; no measurement thresholds invented.
