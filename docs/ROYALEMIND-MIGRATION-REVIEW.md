# RoyaleMind-focused migration — initial review

Snapshot: cc89b707ff770beef54397f48f4aaec047a333d9. This is batch 1 of 3 of a Windows installation upload. Do not treat it as a complete release.

## Verified repository inventory

- The development source is under source/. app/ and app.new/ are installed snapshots; do not overwrite them with unbuilt source.
- source/src/royale/royalemind/live_client contains all 17 modules listed in memory_runtime.py (84 Python files recursively).
- The RoyaleMind arena detector ONNX and metadata are already present.
- The frozen directory contains metadata.json but not approved.onnx. The supplied RoyaleMind distribution also lacked that weight file according to the archive review. Obtain weights only through the publisher's authorized distribution and check integrity.
- The existing adapter is read-only observation, not an end-to-end live model integration. Do not report runtime readiness from file existence.

## Changes in this review

FirstLight and CRForge are retired from the product navigation; their old URLs resolve to model inventory. Backend dependencies and historical source are preserved until a dependency audit and successful builds justify deletion. The model page exposes real desktop-reported integration status, not fabricated data. Privacy and setup copy reflect the existing optional observation backend. No access-control, automation or memory reader behavior is changed.

## Remaining verification

Wait for the other upload batches to finish, reconcile the source tree against the installed snapshots, audit third-party redistribution rights, and test the React build and desktop startup in the Windows development environment. The two installed snapshots and web/dist were not rebuilt by this commit. Do not merge or deploy this review until the current main and tests have been checked.

## Follow-up — distinguish inventory from verified runtime (2026-12-10)
- The model listing no longer treats failed or experimental status checks as ready; size/stat errors are reported as unavailable. Its available count is a local inventory indicator, not an acceptance test.
- The AI Models page reports whether the original reference backend file is present (no process launched) and distinguishes weight verification from runtime validation. Setup completion explicitly states that live memory is not verified.
- Current source inventory at 91db1080d4db00ee563444430d53d972b5752364: the original worker and approved ONNX weight file are absent. No replacement was installed. Obtain publisher-authorized releases only; do not modify activation, substitute unknown weights, access protected game memory, or change root settings.
- For authorized independent offline research, use documented ADB device diagnostics only on permitted devices (https://developer.android.com/tools/adb), and verify ONNX runtime compatibility, model inputs/outputs and representative offline tests (https://onnxruntime.ai/docs/reference/compatibility, https://onnx.ai/get-started.html). An ONNX filename or valid checksum alone does not establish model accuracy.
- Changes are status reporting and inventory only; no live memory reader, remote authentication, gameplay execution or root behavior is modified. No Windows runtime test or EXE build was performed.
