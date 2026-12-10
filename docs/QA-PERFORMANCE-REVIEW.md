# Performance and stability review — initial scope

Baseline 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb. No live performance measurements; status NOT TESTED.

Static risks: source/web/src/lib/use-job.ts uses 250 ms async polling without a visible in-flight guard, which can overlap during slow responses (QA-007). source/web/src/lib/bridge.ts can leave unanswered requests pending (QA-001). source/src/qt_ui/web/bridge.py creates a daemon thread per api.CALLS request; concurrency bounds and shutdown behavior need validation. These are potential causes, not measured resource leaks.

For final acceptance record actual startup-to-ready duration, idle CPU/RSS and process count, repeated setup/reconnect and close/reopen, load test pending bridge calls, and verify process cleanup after normal and abnormal termination. Retain machine configuration, exact commit and time-series data; establish thresholds before deciding PASS. Do not mix synthetic bridge timings with Windows runtime performance.
