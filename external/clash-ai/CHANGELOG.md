# Changelog

## Phase 02 · Read-only phone analysis · 2026-12-03

- Added a reusable PowerShell launcher and local GUI for USB video-only analysis.
- Added the labelled Phone recognition profile, proportional crop padding, ambiguity and duplicate rejection, and cost-badge readiness.
- Recorded each analyzed frame, tactical outcome, crop and confidence in repeatable local diagnostics. Added a labelled benchmark and tests for read-only capture and stale frames.

## Baseline candidate · 2026-12-03

- FIX-001 clamps the recorded-video sampling step to at least one frame. A synthetic 1 FPS fixture covers the original crash.
- FIX-002 decompresses the hand template image array once before feature extraction.
- Captured the Windows dependency set and added a PowerShell setup and validation entry point.
- Recorded model mappings, checksums and offline evidence. See [baseline validation](reports/BASELINE_VALIDATION.md).

The original commits and [upstream changelog context](HANDOFF.md) remain part of the project history.
