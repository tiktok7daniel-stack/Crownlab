# Implementation and acceptance criteria

## Architecture

Original FirstLight UI -> model manager and session controller -> validated ObservationV1 -> V4 policy inference -> ActionV1 output for evaluation. An optional KataCR vision adapter may supply observations from recordings or an authorized environment. The original offline runner remains available.

## Implementation order

1. Import an exact, licensed FirstLight source revision and retain its notices. Record the revision and dependency versions.
2. Reconcile local modifications against the imported baseline; do not overwrite unrelated upstream changes.
3. Translate all visible Chinese strings to English, including dialogs, deck labels, settings and logs. Preserve protocol keys, lookup semantics and stable identifiers. Keep the original launcher and layout.
4. Register the existing checkpoints using their actual paths, hashes, rulesets and card mappings. Verify architecture and tensor compatibility individually. Do not mix incompatible model versions.
5. Evaluate KataCR vision separately on labeled recordings. Measure unit/card recognition, board coordinate error, tracking stability and elixir error. Convert only validated observations; stop on missing or stale critical state.
6. Test policy inference in the original offline runner and against recorded observations. Measure median and p95 latency after warmup. Keep GPU fallback explicit.
7. Integrate the validated adapter into the existing interface without adding another window or dashboard. Keep unverified connection modes disabled.
8. Prepare one Windows launcher and repeatable installation instructions. Test on a clean environment before release.

## Release gates

- Upstream source and licensing verified.
- Existing interface opens and original match/replay features still work.
- All user-facing strings are English; no protocol or data IDs changed.
- Every advertised model is independently load-tested against its matching game data.
- Observation contract and offline integration tests pass; no synthetic result is described as live game data.
- Full offline test match succeeds, with clean stop and restart.
- No credentials, APKs or proprietary assets are committed.
- Windows/CUDA test results recorded from the target environment.

## Current limitations

The user's local machine is unavailable. The six local checkpoints, modified files and local reports are not yet imported into this repository. A working connection to the official or private online game has not been established. Do not claim online support or release readiness based on offline tests.
