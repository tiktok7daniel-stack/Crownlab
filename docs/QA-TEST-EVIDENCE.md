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

## Phase II local execution — 2026-12-10

Environment: Linux, Python 3.13.5, Node 22.16.0. No PowerShell, Windows, MuMu, installer, live app or full Git checkout.

Pinned refs: Core 865b34d340de5b1e2cb3b7c1f1d6d5542e8dd0bb; UI 4ce7727671559b1c90139b37827c114351298438; Deployment ba24a7c180224adf2c213fab2bcc1d9d2e9fa891; QA parent 9604aaf99b75f8781bb4968b9bb21575b0b05825.

Existing local Phase I fixture tree retained. Re-ran the prior Python discovery before adding Phase II tests: 11 top-level cases, 9 PASS, 2 FAIL (4 failure records including three path subcases). Re-ran bridge-regression.cjs: 1 PASS, 2 FAIL. The local bridge.ts Git blob 599b3ef6f699f88548e48ca82697a61cc01d3ab7 matches both Core and UI snapshots; the original Python product bodies are excerpts, not full module blobs. Old cases did not exercise a repaired revision because the affected code is unchanged.

New Python test source local Git blob: 0009cb84ebc0f2c8695d7332245646be55778894. Actual function bodies copied verbatim from pinned source ranges into minimal local modules for AST extraction; full product modules not executed.

```text
python -m unittest discover -s source/tests/qa_independent -p test_phase2_core.py -v
test_deck_storage_missing_recovers ... ok
test_deck_storage_non_object_recovers ... ERROR: AttributeError (list has no get)
test_failed_blocking_save_is_not_clean ... FAIL: False unexpectedly found in [False]
test_mumu_display_boundaries ... ok
test_settings_non_object_recovers ... ERROR: AttributeError (list has no items)
test_settings_valid_merge ... ok
test_startup_pid_must_be_integer ... FAIL: True is not false
test_update_metadata_non_object_rejected_cleanly ... ERROR: AttributeError (list has no get)
Ran 8 tests in 0.010s
FAILED (failures=2, errors=3)
```

New UI test source local Git blob: 25ad58212d7711c0b7324ce4f090753c86585506. Complete local deck-workspace.ts matches UI Git blob 5698e433334aacf3de32b962f68ffa5c73cda313 byte-for-byte; Node executed actual exported functions with synthetic localStorage.

```text
node --experimental-strip-types --test source/scripts/qa/deck-storage-regression.mjs
ok 1 - malformed JSON falls back
ok 2 - valid draft survives reload
not ok 3 - valid JSON with missing draft slots is rejected
not ok 4 - active deck with non-array cards is rejected
ok 5 - deck receipt binds account and device
# tests 5
# pass 3
# fail 2
```

New tests: 13 top-level, 6 PASS, 7 FAIL/error. Combined rerun: 27 top-level, 16 PASS, 11 FAIL/error. These are isolated contract tests, not coverage of all product functions.

Deployment static source check: verify-installer.ps1 blob 67c3c7237320d4e9659237cbca7f7108cc7dd7c3. Raw and contents fetch agree: malformed parameter on line 3, duplicate body starts line 18, two Get-AuthenticodeSignature occurrences, two ErrorActionPreference assignments. No actual PowerShell parsing or execution; deployment-contract.ps1 supplied for Windows. No full checkout/CI runner execution, dependency scan, performance measurement or installed candidate. See QA-PHASE2-ACCEPTANCE.md.

### Phase II additional signing tests

Linux Python 3.13.5, cryptography 46.0.4. Used manually copied actual canonical, manifest_identity, metadata and validate_package function bodies from pinned Core; no full source module hash claimed. Test source local Git blob b91a0b30295b1fcae550363eddbf7e678f146480.

```text
python -m unittest discover -s source/tests/qa_independent -p test_signed_acceptance_edges.py -v
test_signed_boolean_size_rejected ... ok
test_signed_noncanonical_metadata_rejected ... ok
test_signed_wrong_repository_rejected ... ok
test_staged_candidate_requires_build_manifest ... FAIL
  AssertionError: ValueError not raised
test_valid_signed_metadata ... ok
Ran 5 tests in 0.056s
FAILED (failures=1)
```

All signing keys were generated in memory for synthetic tests. No production key, signed installer or network was used. Final Phase II new count: 18 cases (10 PASS, 8 FAIL/error); combined with previous rerun: 32 cases (20 PASS, 12 FAIL/error). Actual signed update, rollback, Authenticode and installed-tree verification remain NOT TESTED/BLOCKED. QA-013 is separate static failure.

## Latest-fix checkpoint — separate from original red runs

Core 8a1b8dd12059366bb6cee11f7784c1ca1851c13f and UI 4a022c5e35f56a90682428aadad688a5cb2faafd. Local Core source bodies copied verbatim into minimal AST fixtures; exact full Python modules not claimed. Complete new bridge.ts matched Git blob 7d788a2da93067796a012a572b2d520eff920b66.

```text
python -m unittest discover -s source/tests/qa_independent -p test_baseline_regressions.py -v
test_malformed_bridge_request_does_not_dispatch ... ok
test_windows_reserved_device_names_rejected ... ok
Ran 2 tests in 0.002s
OK

node source/scripts/qa/bridge-regression.cjs
PASS valid reply resolves
PASS malformed reply rejects without escaping signal callback
PASS missing reply has a bounded timeout
```

Complete job-polling.ts matched Git blob b424848d5865990d1135bee9efd3b8e0133e2ff2. Independent test local Git blob 4698fded1a46a9472199ef0d928174413740bf88.

```text
node --experimental-strip-types --test source/scripts/qa/job-polling-regression.mjs
ok 1 - QA-007: 100 concurrent poll attempts collapse to one; rejection permits recovery
ok 2 - QA-007: replaced job is not overwritten by late old reply
ok 3 - QA-007: stale sequence is ignored and retained event history is bounded
# tests 3
# pass 3
# fail 0
```

Phase II added-case totals: 21 cases, 13 PASS, 8 FAIL/error. Old four red regressions now pass in updated isolated source, but this is not a single combined candidate test.

Independent retrieval of Agent 04 Windows CI log run 48547735509, job 149156248619: tested 5416d184266347c889c098ebdbc0b52e49dedb2c; completed success. Raw result lines reported 17 passed, 0 failed in Windows PowerShell 5.1.20348.5773, and 17 passed, 0 failed in PowerShell 7.6.10. Compared all four tool and test harness blob IDs to f93e53bd904158569e86e2a7fddae14c4fcfcbfd; equal. This evidence is external Agent 04 CI, not a locally executed Windows test.

Core CI run 48548686245, job 149159546261: failure at Resolve Windows wheel hashes (proposal only). Logs: ERROR: Could not find a version that satisfies the requirement pure-python-adb (from versions: none); ERROR: No matching distribution found for pure-python-adb. Source manifest tests/build/stage/browser steps passed, lock artifact and installer skipped. No production release or actual Windows/MuMu/installer/rollback acceptance.
