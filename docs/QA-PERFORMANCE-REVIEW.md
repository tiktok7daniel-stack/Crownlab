# Performance and stability review — initial scope

Baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb. No live performance measurements; status NOT TESTED.

Static risks: source/web/src/lib/use-job.ts uses 250 ms async polling without a visible in-flight guard, which can overlap during slow responses (QA-007). source/web/src/lib/bridge.ts can leave unanswered requests pending (QA-001). source/src/qt_ui/web/bridge.py creates a daemon thread per api.CALLS request; concurrency bounds and shutdown behavior need validation. These are potential causes, not measured resource leaks.

For final acceptance record actual startup-to-ready duration, idle CPU/RSS and process count, repeated setup/reconnect and close/reopen, load test pending bridge calls, and verify process cleanup after normal and abnormal termination. Retain machine configuration, exact commit and time-series data; establish thresholds before deciding PASS. Do not mix synthetic bridge timings with Windows runtime performance.

## Phase II

UI polling and bridge source blobs unchanged at 4ce7727671559b1c90139b37827c114351298438; QA-001/007 risks remain. New UI Setup uses in-flight and scope guards around setup_check; this is static evidence of a control, not a measured runtime result. The synthetic suites were timed only as test execution, not startup, CPU, RSS or load performance. Actual process supervision, child cleanup, performance and stress remain NOT TESTED. See QA-PHASE2-ACCEPTANCE.md for real runtime gate.

### Latest-fix checkpoint

Independent synthetic polling test at 4a022c5e35f56a90682428aadad688a5cb2faafd: 100 concurrent poll attempts while one request pending produced exactly one transport call, recovery after rejection succeeded, stale job reply ignored and log bounded to 300 events. 3/3 passed. This closes the isolated polling contract gap only; actual process and UI load, Qt performance, CPU, RSS and startup timing remain NOT TESTED.
