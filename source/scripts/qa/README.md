# Independent QA — Crownlab 8.1.0

Run from the repository root, against a detached checkout of the exact candidate plus the QA files from this branch. No merge is implied.

- `python -m unittest discover -s source/tests/qa_independent -p test_candidate_verifier.py -v` — synthetic verifier unit tests.
- `python -m unittest discover -s source/tests/qa_independent -p test_baseline_regressions.py -v` — product regressions; failures are release findings.
- `node source/scripts/qa/bridge-regression.cjs` — compiles the actual TypeScript bridge using a local TypeScript compiler and tests simulated replies (no network or real Qt).
- `python source/scripts/qa/verify_candidate.py --root "C:/QA/installed" --expected "C:/QA/trusted/BUILD-MANIFEST.json" --commit <40-hex-candidate-commit> --version 8.1.0` — read-only comparison. Obtain the expected manifest independently from a trusted CI artifact, never from the installed tree. This does not authenticate signatures or verify live functionality.

Windows manual acceptance: use a disposable VM and fresh installation directory; record exact commit, OS build, executable hash, signature status and installer exit code. Check startup readiness, second-launch behavior, process identity, normal close, crash/restart, user data before/after update and rollback. Use a disposable MuMu instance without any game access: absent executable, invalid path, 0/1/multiple Android devices, reconnect after port changes, Android 12/15, display/DPI changes and failed save. Record observations and timestamped logs without identifiers or secrets. Do not mark runtime PASS using synthetic tests. Do not run installer or update on production data.

Status vocabulary: PASS, FAIL, PARTIAL, NOT TESTED, BLOCKED. No stable publication from this branch.
