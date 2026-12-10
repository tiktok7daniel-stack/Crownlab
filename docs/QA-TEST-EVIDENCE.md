# Independent QA execution evidence

Product baseline: 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb. QA implementation: b3091607c40a0f74c2d3163e75b93110188d4023.
Execution environment: Linux, Python 3.13.5, Node 22.16.0, TypeScript 5.8.3 (local compiler, not the project's locked compiler). No full product checkout, real Qt, Windows, emulator, game, or installer was executed.

## Verified Git blob identities

The manually reconstructed local files below were hashed with git hash-object and compared with GitHub fetch_file blob SHAs. They matched byte-for-byte.

| File | Git blob SHA |
|---|---|
| source/scripts/qa/verify_candidate.py | 45a7fc900c7d4dc085c3a8d69ff6f050aff50cea |
| source/tests/qa_independent/test_candidate_verifier.py | 60561094c6f938dbf6c349a5e1a10db54458876e |
| source/tests/qa_independent/test_baseline_regressions.py | fb5e1bf0088960e1d85fc049a7d4f520df8eb654 |
| source/scripts/qa/bridge-regression.cjs | 399ca9ca31abf257bbb1ebba737d100cca7a4b2e |
| baseline source/web/src/lib/bridge.ts | 599b3ef6f699f88548e48ca82697a61cc01d3ab7 |

## Commands and observed results

```text
python -m unittest discover -s source/tests/qa_independent -p test_candidate_verifier.py -v
test_case_collision ... ok
test_changed_manifest ... ok
test_exact_fixture ... ok
test_extra_file ... ok
test_manifest_not_self_trusted ... ok
test_missing_file ... ok
test_tampering_same_length ... ok
test_windows_unsafe_paths ... ok
test_wrong_commit ... ok
Ran 9 tests in 0.040s
OK
Exit code: 0

python -m unittest discover -s source/tests/qa_independent -p test_baseline_regressions.py -v
test_malformed_bridge_request_does_not_dispatch ... FAIL
  AssertionError: [True] != []
test_windows_reserved_device_names_rejected ... FAIL
  NUL.txt: ValueError not raised
  dir/CON: ValueError not raised
  COM1.log: ValueError not raised
Ran 2 tests in 0.003s
FAILED (failures=4)
Exit code: 1

node source/scripts/qa/bridge-regression.cjs
PASS valid reply resolves
FAIL malformed reply rejects without escaping signal callback
  true !== false
FAIL missing reply has a bounded timeout
  'pending' instead of 'rejected'
Exit code: 1
```

The Python product test exercised the actual manually copied baseline safe_rel and Bridge.request method bodies in minimal files, not a fully fetched source tree. No Git blob match is claimed for these two partial modules. The TypeScript test used the complete baseline bridge.ts and synthetic Qt transport, with exact blob match. The acceptance verifier used synthetic payloads, not an installer. Total: 14 top-level test cases: 10 PASS, 4 FAIL (three path subcases in one failure). Full checkout, Windows, real Qt, dependency audits, real install/update and performance remain NOT TESTED or BLOCKED. Existing baseline CI success is separate: https://github.com/tiktok7daniel-stack/Crownlab/actions/runs/48544247444.
